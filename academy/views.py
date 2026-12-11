"""Xenex Academy pages: accounts, my courses, course player, checkout, orders, certificates."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core import content  # noqa: F401
from core.settings_models import current as current_settings
from core.models import Course
from core.notify import alert
from core.security import is_spam, note_submission, rate_limited

from .forms import CheckoutForm, LoginForm, ProfileForm, RegisterForm
from .models import (Certificate, CourseAccess, Lesson, LessonProgress, Order, StudentProfile, grant_access,
                     has_access)

REMEMBER_SECONDS = 60 * 60 * 24 * 14


def student_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('academy:login')}?next={request.get_full_path()}")
        return view(request, *args, **kwargs)
    return wrapper


def _profile(user):
    profile = getattr(user, "student", None)
    if profile is None:
        name = user.get_full_name() or user.get_username()
        profile, _ = StudentProfile.objects.get_or_create(user=user, defaults={"full_name": name})
    return profile


def _next(request, default):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}, require_https=request.is_secure()) \
            and not nxt.startswith("/admin"):
        return nxt
    return default


def _ctx(request, **extra):
    return {"nav": "academy", "acnav": extra.pop("acnav", ""), **extra}


def _lessons(course, user=None):
    """Published lessons grouped by section, with completion flags for `user`."""
    lessons = list(Lesson.objects.filter(course=course, status="published").select_related("section"))
    done = set()
    if user is not None and user.is_authenticated:
        done = set(LessonProgress.objects.filter(user=user, lesson__in=lessons).values_list("lesson_id", flat=True))
    sections, current = [], None
    for les in lessons:
        les.done = les.pk in done
        if current is None or current["section"].pk != les.section_id:
            current = {"section": les.section, "lessons": [], "minutes": 0, "done": 0}
            sections.append(current)
        current["lessons"].append(les)
        current["minutes"] += les.duration_minutes
        current["done"] += les.done
    total = len(lessons)
    return {"sections": sections, "lessons": lessons, "total": total, "done": len(done),
            "minutes": sum(x.duration_minutes for x in lessons),
            "percent": round(len(done) * 100 / total) if total else 0}


def _academy_course(slug):
    course = Course.objects.filter(slug=slug, sell_online=True).exclude(status="draft").first()
    if course is None:
        raise Http404
    return course


# --------------------------------------------------------------------------- accounts

def register(request):
    if request.user.is_authenticated:
        return redirect(_next(request, reverse("academy:dashboard")))
    form = RegisterForm()
    if request.method == "POST":
        if is_spam(request):
            return redirect("academy:register")
        form = RegisterForm(request.POST)
        if rate_limited(request, "register", limit=5, minutes=60):
            messages.error(request, "Too many sign-ups from this connection. Please try again later.")
        elif form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()
            except IntegrityError:
                form.add_error("email", "An account with this email already exists.")
            else:
                note_submission(request, "register")
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                messages.success(request, f"Welcome to Xenex Academy, {user.first_name}! Your account is ready.")
                return redirect(_next(request, reverse("academy:dashboard")))
    return render(request, "academy/register.html", _ctx(request, form=form, next=_next(request, "")))


def login_view(request):
    if request.user.is_authenticated and not request.user.is_staff:
        return redirect(_next(request, reverse("academy:dashboard")))
    form = LoginForm()
    if request.method == "POST":
        form = LoginForm(request.POST)
        if rate_limited(request, "student-login", limit=8, minutes=15):
            messages.error(request, "Too many failed sign-in attempts. Please wait 15 minutes or reset your password.")
        elif form.is_valid():
            email = form.cleaned_data["email"].strip().lower()
            user = authenticate(request, username=email, password=form.cleaned_data["password"])
            if user is None:
                from django.contrib.auth import get_user_model
                match = get_user_model().objects.filter(email__iexact=email).first()
                if match is not None:
                    user = authenticate(request, username=match.get_username(), password=form.cleaned_data["password"])
            if user is not None and user.is_staff:
                # Team accounts must use the dashboard login, which enforces lockout and two-factor login.
                messages.error(request, "This is a team account. Please sign in through the dashboard.")
                return redirect("control:login")
            if user is None or not user.is_active:
                note_submission(request, "student-login")
                messages.error(request, "The email or password is incorrect.")
            else:
                login(request, user)
                if form.cleaned_data.get("remember"):
                    request.session.set_expiry(REMEMBER_SECONDS)
                return redirect(_next(request, reverse("academy:dashboard")))
    return render(request, "academy/login.html", _ctx(request, form=form, next=_next(request, "")))


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have signed out.")
    return redirect("academy:login")


@student_required
def account(request):
    profile = _profile(request.user)
    pform = ProfileForm(instance=profile)
    pwform = PasswordChangeForm(request.user)
    if request.method == "POST":
        if request.POST.get("form") == "password":
            pwform = PasswordChangeForm(request.user, request.POST)
            if pwform.is_valid():
                user = pwform.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Your password has been changed.")
                return redirect("academy:account")
        else:
            pform = ProfileForm(request.POST, instance=profile)
            if pform.is_valid():
                pform.save()
                messages.success(request, "Your details have been saved.")
                return redirect("academy:account")
    return render(request, "academy/account.html", _ctx(request, acnav="account", pform=pform, pwform=pwform,
                                                         profile=profile))


# --------------------------------------------------------------------------- portal

def _catalog():
    return (Course.objects.filter(sell_online=True).exclude(status="draft")
            .annotate(n_lessons=Count("lessons", filter=Q(lessons__status="published"))))


def dashboard(request):
    """Signed-in students see My learning; visitors see the public course catalog."""
    if not request.user.is_authenticated:
        return render(request, "academy/catalog.html", _ctx(
            request, catalog=_catalog(), classroom=list(Course.public())))
    user = request.user
    access = list(CourseAccess.objects.filter(user=user).select_related("course").order_by("-granted_at"))
    mine = []
    for a in access:
        if not a.is_valid:
            continue
        data = _lessons(a.course, user)
        last = (LessonProgress.objects.filter(user=user, lesson__course=a.course)
                .order_by("-completed_at").select_related("lesson").first())
        nxt = next((les for les in data["lessons"] if not les.done), None)
        mine.append({"course": a.course, "access": a, "data": data, "next": nxt,
                     "last_at": last.completed_at if last else None,
                     "certificate": Certificate.objects.filter(user=user, course=a.course, is_revoked=False).first()})
    owned = {m["course"].pk for m in mine}
    pending = list(Order.objects.filter(user=user, status="pending").select_related("course"))
    catalog = _catalog().exclude(pk__in=owned)
    stats = {"courses": len(mine), "completed": sum(1 for m in mine if m["data"]["total"] and m["data"]["percent"] == 100),
             "lessons": LessonProgress.objects.filter(user=user).count(),
             "certificates": Certificate.objects.filter(user=user, is_revoked=False).count()}
    return render(request, "academy/dashboard.html", _ctx(
        request, acnav="courses", mine=mine, pending=pending, catalog=catalog, stats=stats,
        profile=_profile(user)))


def course(request, slug):
    """Course overview inside the Academy: curriculum, progress, buy or continue."""
    course = _academy_course(slug)
    owned = has_access(request.user, course)
    data = _lessons(course, request.user)
    nxt = next((les for les in data["lessons"] if not les.done), data["lessons"][0] if data["lessons"] else None)
    pending = None
    if request.user.is_authenticated and not owned:
        pending = Order.objects.filter(user=request.user, course=course, status="pending").first()
    cert = None
    if request.user.is_authenticated:
        cert = Certificate.objects.filter(user=request.user, course=course, is_revoked=False).first()
    return render(request, "academy/course.html", _ctx(
        request, acnav="courses", course=course, owned=owned, data=data, next_lesson=nxt, pending=pending,
        certificate=cert))


def lesson(request, slug, lesson_slug):
    course = _academy_course(slug)
    les = get_object_or_404(Lesson.objects.select_related("section"), course=course, slug=lesson_slug)
    owned = has_access(request.user, course)
    if les.status != "published" and not (request.user.is_authenticated and request.user.is_staff):
        raise Http404
    if not (owned or les.is_preview):
        if not request.user.is_authenticated:
            messages.info(request, "Sign in to continue learning.")
            return redirect(f"{reverse('academy:login')}?next={request.path}")
        messages.info(request, "This lesson is part of the full course. Enroll to unlock every lesson.")
        return redirect("academy:course", slug=course.slug)
    data = _lessons(course, request.user)
    ids = [x.pk for x in data["lessons"]]
    i = ids.index(les.pk) if les.pk in ids else -1
    prev_l = data["lessons"][i - 1] if i > 0 else None
    next_l = data["lessons"][i + 1] if 0 <= i < len(ids) - 1 else None
    done = request.user.is_authenticated and LessonProgress.objects.filter(user=request.user, lesson=les).exists()
    return render(request, "academy/lesson.html", _ctx(
        request, acnav="courses", course=course, lesson=les, data=data, owned=owned, prev_lesson=prev_l,
        next_lesson=next_l, done=done, position=i + 1))


@student_required
@require_POST
def complete(request, slug, lesson_slug):
    course = _academy_course(slug)
    les = get_object_or_404(Lesson, course=course, slug=lesson_slug, status="published")
    if not has_access(request.user, course):
        raise Http404
    if request.POST.get("undo"):
        LessonProgress.objects.filter(user=request.user, lesson=les).delete()
        return redirect(les.get_url())
    LessonProgress.objects.get_or_create(user=request.user, lesson=les)
    data = _lessons(course, request.user)
    if data["total"] and data["done"] >= data["total"] and not request.user.is_staff:
        cert, created = Certificate.objects.get_or_create(
            user=request.user, course=course,
            defaults={"student_name": _profile(request.user).full_name, "course_title": course.title})
        if created:
            messages.success(request, "Congratulations! You completed the course and earned your certificate.")
            return redirect(cert.get_url())
    nxt = next((x for x in data["lessons"] if not x.done), None)
    return redirect(nxt.get_url() if nxt else reverse("academy:course", args=[course.slug]))


# --------------------------------------------------------------------------- buying

@student_required
def checkout(request, slug):
    course = _academy_course(slug)
    user = request.user
    if user.is_staff:
        messages.info(request, "Team accounts already have access to every course.")
        return redirect("academy:course", slug=course.slug)
    if has_access(user, course):
        return redirect("academy:course", slug=course.slug)
    if not course.is_open:
        messages.error(request, "This course isn't open for new students right now.")
        return redirect("academy:course", slug=course.slug)
    price = course.academy_price

    if not price:  # free course: enroll straight away
        if request.method == "POST":
            order = Order.objects.create(user=user, course=course, amount=0, method="free", status="paid")
            grant_access(user, course, order=order, source="free")
            messages.success(request, f"You're enrolled in {course.title}. Enjoy the course!")
            return redirect("academy:course", slug=course.slug)
        return render(request, "academy/checkout.html", _ctx(request, course=course, price=0, free=True))

    pending = Order.objects.filter(user=user, course=course, status="pending").first()
    if pending:
        return redirect("academy:order", reference=pending.reference)

    methods = current_settings().payment_methods()
    form = CheckoutForm(methods=methods, initial={"payer_name": _profile(user).full_name,
                                                  "method": methods[0]["key"] if methods else "other"})
    if request.method == "POST":
        form = CheckoutForm(request.POST, methods=methods)
        if rate_limited(request, "checkout", limit=6, minutes=30):
            messages.error(request, "You've submitted several orders in a short time. Please wait and try again.")
        elif form.is_valid():
            order = form.save(commit=False)
            order.user, order.course, order.amount, order.course_title = user, course, price, course.title
            order.save()
            note_submission(request, "checkout")
            alert(request, f"New Academy order {order.reference}: {course.title}",
                  [f"Student: {_profile(user).full_name} <{user.email}>",
                   f"Amount: Rs. {order.amount} via {order.get_method_display()}",
                   f"Paid from: {order.payer_name} · Transaction ID: {order.transaction_id}"],
                  f"/admin/m/orders/{order.pk}/")
            return redirect("academy:order", reference=order.reference)
    return render(request, "academy/checkout.html", _ctx(
        request, course=course, price=price, form=form, methods=methods, free=False))


@student_required
def orders(request):
    items = Order.objects.filter(user=request.user).select_related("course")
    total = items.filter(status="paid").aggregate(s=Sum("amount"))["s"] or 0
    return render(request, "academy/orders.html", _ctx(request, acnav="orders", orders=items, total=total))


@student_required
def order(request, reference):
    obj = get_object_or_404(Order.objects.select_related("course"), reference=reference, user=request.user)
    return render(request, "academy/order.html", _ctx(request, acnav="orders", order=obj,
                                                      methods=current_settings().payment_methods()))


# --------------------------------------------------------------------------- certificates

def certificate(request, code):
    cert = get_object_or_404(Certificate.objects.select_related("course"), code=code.upper())
    return render(request, "academy/certificate.html", _ctx(
        request, cert=cert, is_owner=request.user.is_authenticated and cert.user_id == request.user.pk))


@student_required
def certificates(request):
    items = Certificate.objects.filter(user=request.user).select_related("course")
    return render(request, "academy/certificates.html", _ctx(request, acnav="certificates", certs=items))


def notify_student_paid(order, request=None):
    """Email the student that their payment was confirmed (only when email is configured)."""
    from django.conf import settings
    if not getattr(settings, "EMAIL_HOST", "") or not order.user.email:
        return
    link = ""
    if request is not None and order.course:
        link = f"{request.scheme}://{request.get_host()}{reverse('academy:course', args=[order.course.slug])}"
    try:
        send_mail(f"Your access to {order.course_title} is ready",
                  f"Hello,\n\nWe've confirmed your payment for {order.course_title} (order {order.reference}).\n"
                  f"You can start learning now: {link or '/academy/'}\n\nXenex Academy",
                  settings.DEFAULT_FROM_EMAIL, [order.user.email], fail_silently=True)
    except Exception:
        pass
