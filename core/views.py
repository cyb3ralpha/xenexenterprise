"""Public page views for the Xenex Enterprise website."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse, HttpResponsePermanentRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from . import content
from .forms import ContactForm, EnrollmentForm, ServiceInquiryForm, SubscribeForm
from .models import BlogPost, Course, Newsletter, Service
from .notify import alert, notify_visitor
from .settings_models import current as current_settings
from .security import is_spam, note_submission, rate_limited

TOO_MANY = "You've sent several requests in a short time. Please wait a few minutes and try again."


def _can_preview(request, perm):
    """Staff with view permission may preview unpublished records with ?preview=1."""
    u = request.user
    return request.GET.get("preview") == "1" and u.is_authenticated and u.is_staff and u.has_perm(perm)


# --------------------------------------------------------------------------- pages

def home(request):
    return render(request, "pages/home.html", {
        "services": list(Service.public().filter(is_featured=True)[:6]),
        "fallback_services": content.FALLBACK_SERVICES,
        "posts": list(BlogPost.public()[:3]),
        "accents": content.ACCENTS, "process": content.PROCESS, "philosophy": content.PHILOSOPHY,
        "industries": content.INDUSTRIES,
        "nav": "home",
    })


def about(request):
    cfg = current_settings()
    return render(request, "pages/about.html", {
        "stats": content.STATS, "values": content.VALUES,
        "mission_title": cfg.mission_title, "mission_body": cfg.mission,
        "vision_title": cfg.vision_title, "vision_body": cfg.vision,
        "nav": "about",
    })


def services(request):
    return render(request, "pages/services.html", {"services": list(Service.public()), "nav": "services"})


def service_detail(request, slug):
    if _can_preview(request, "core.view_service"):
        service = get_object_or_404(Service, slug=slug)
    else:
        service = Service.public().filter(slug=slug).first()
        if service is None:
            return redirect("services")
    others = Service.public().exclude(pk=service.pk).order_by("-is_featured", "-created_at")[:4]
    return render(request, "pages/service_detail.html", {
        "service": service, "others": others, "nav": "services", "preview": service.status != "published"})


def service_inquiry(request, slug=None):
    selected = Service.public().filter(slug=slug).first() if slug else None
    form = ServiceInquiryForm(initial={"service": selected.pk} if selected else None)
    if request.method == "POST":
        if is_spam(request):
            messages.success(request, "Thank you for your inquiry! We will contact you within 24 hours.")
            return redirect(request.path)
        form = ServiceInquiryForm(request.POST)
        if rate_limited(request, "inquiry"):
            messages.error(request, TOO_MANY)
        elif form.is_valid():
            inquiry = form.save()
            note_submission(request, "inquiry")
            alert(request, f"New service inquiry: {inquiry.service_name}",
                  [f"From: {inquiry.name} <{inquiry.email}> {inquiry.phone}", "", inquiry.message],
                  f"/admin/m/service-inquiries/{inquiry.pk}/", reply_to=inquiry.email)
            notify_visitor(inquiry.email, f"We received your {inquiry.service_name} inquiry",
                           f"Hello {inquiry.name},\n\nThank you for contacting Xenex Enterprise about "
                           f"{inquiry.service_name}. Our team will get back to you within 24 hours.\n\n"
                           "If you have anything to add, just reply to this email.")
            messages.success(request, f"Thank you for your inquiry about {inquiry.service_name}! "
                                      "We will contact you within 24 hours.")
            return redirect(request.path)
    return render(request, "pages/service_inquiry.html", {
        "form": form, "selected": selected, "all_services": Service.public().order_by("name"),
        "others": Service.public().order_by("-is_featured", "-created_at")[:6], "nav": "services"})


def courses(request):
    return render(request, "pages/courses.html", {"courses": list(Course.public()), "nav": "courses"})


def course_detail(request, slug):
    if _can_preview(request, "core.view_course"):
        course = get_object_or_404(Course, slug=slug)
    else:
        course = Course.public().filter(slug=slug).first()
        if course is None:
            return redirect("courses")
    others = Course.public().exclude(pk=course.pk)[:4]
    return render(request, "pages/course_detail.html", {
        "course": course, "others": others, "nav": "courses", "preview": course.status == "draft"})


def enroll(request, slug=None):
    course = None
    if slug:
        course = Course.objects.filter(slug=slug, status="active").first()
        if course is None:
            return redirect("courses")

    done = request.session.pop("enrolled", None) if request.method == "GET" and request.GET.get("done") else None
    form = EnrollmentForm(initial={"course": course.pk} if course else None)
    if request.method == "POST":
        if is_spam(request):
            return redirect(request.path)
        form = EnrollmentForm(request.POST)
        if rate_limited(request, "enroll", limit=5, minutes=30):
            messages.error(request, TOO_MANY)
        elif form.is_valid():
            enrollment = form.save()
            note_submission(request, "enroll")
            alert(request, f"New course enrollment: {enrollment.course_name}",
                  [f"{enrollment.full_name} <{enrollment.email}> {enrollment.phone}",
                   f"City: {enrollment.city or '-'} · Mode: {enrollment.get_learning_mode_display()}",
                   f"Reference: {enrollment.reference}"],
                  f"/admin/m/enrollments/{enrollment.pk}/", reply_to=enrollment.email)
            notify_visitor(enrollment.email, f"Your enrollment request: {enrollment.course_name}",
                           f"Hello {enrollment.full_name},\n\nWe received your enrollment request for "
                           f"{enrollment.course_name} (reference {enrollment.reference}). Our team will contact "
                           "you within 24 hours with the next steps.\n\nQuestions? Just reply to this email.")
            request.session["enrolled"] = {"name": enrollment.full_name, "course": enrollment.course_name,
                                           "reference": enrollment.reference}
            return redirect(request.path + "?done=1")
    if form.is_bound and getattr(form, "cleaned_data", {}).get("course"):
        course = form.cleaned_data["course"]
    return render(request, "pages/enroll.html", {
        "form": form, "course": course, "done": done, "slug": slug,
        "courses": Course.objects.filter(status="active").order_by("title"), "nav": "courses"})


def blog(request):
    page_obj = Paginator(BlogPost.public(), 6).get_page(request.GET.get("page"))
    return render(request, "pages/blog.html", {"page_obj": page_obj, "nav": "blog"})


def blog_detail(request, slug):
    if _can_preview(request, "core.view_blogpost"):
        post = get_object_or_404(BlogPost, slug=slug)
    else:
        post = BlogPost.public().filter(slug=slug).first()
        if post is None:
            return redirect("blog")
    recent = BlogPost.public().exclude(pk=post.pk)[:4]
    return render(request, "pages/blog_detail.html", {
        "post": post, "recent": recent, "nav": "blog", "preview": not post.is_public})


def newsletter(request):
    form = SubscribeForm()
    if request.method == "POST":
        if is_spam(request):
            messages.success(request, "Thank you for subscribing to our newsletter!")
            return redirect("newsletter")
        form = SubscribeForm(request.POST)
        if rate_limited(request, "subscribe", limit=10):
            messages.error(request, "Please wait a few minutes before trying again.")
        elif form.is_valid():
            created = form.save()
            note_submission(request, "subscribe")
            email = form.cleaned_data["email"].strip().lower()
            if created:
                alert(request, "New newsletter subscriber", [f"Email: {email}"],
                      "/admin/m/subscribers/", reply_to=email)
                notify_visitor(email, "Welcome to the Xenex newsletter",
                               "Hello,\n\nThanks for subscribing to the Xenex Enterprise newsletter. You'll get "
                               "practical updates on AI, cyber security, web development and new Xenex Academy "
                               "courses.\n\nHave a question or a project in mind? Just reply to this email.")
            messages.success(request, "Thank you for subscribing to our newsletter!" if created
                             else "You are already subscribed! Your subscription has been reactivated.")
            return redirect(reverse("newsletter") + "#subscribe")
        else:
            messages.error(request, form.errors["email"][0])
    return render(request, "pages/newsletter.html", {
        "form": form, "issues": Newsletter.public()[:6], "nav": "newsletter"})


def newsletter_detail(request, slug):
    if _can_preview(request, "core.view_newsletter"):
        issue = get_object_or_404(Newsletter, slug=slug)
    else:
        issue = Newsletter.public().filter(slug=slug).first()
        if issue is None:
            return redirect("newsletter")
    return render(request, "pages/newsletter_detail.html", {
        "issue": issue, "nav": "newsletter", "preview": issue.status != "published"})


def contact(request):
    course = Course.public().filter(slug=request.GET.get("enroll", "")).first() if request.GET.get("enroll") else None
    initial = {}
    if course:
        initial = {"subject": "Course Enrollment", "message": f"I would like to enroll in the {course.title} course."}
    elif request.GET.get("subject") in dict(content.CONTACT_SUBJECTS):
        initial = {"subject": request.GET["subject"]}
    form = ContactForm(initial=initial)
    if request.method == "POST":
        if is_spam(request):
            messages.success(request, "Thank you for your message! We will get back to you soon.")
            return redirect("contact")
        form = ContactForm(request.POST)
        if rate_limited(request, "contact"):
            messages.error(request, TOO_MANY)
        elif form.is_valid():
            msg = form.save()
            note_submission(request, "contact")
            alert(request, f"New contact message: {msg}",
                  [f"From: {msg.name} <{msg.email}> {msg.phone}", "", msg.message], f"/admin/m/inquiries/{msg.pk}/",
                  reply_to=msg.email)
            notify_visitor(msg.email, "We received your message",
                           f"Hello {msg.name},\n\nThank you for contacting Xenex Enterprise. We received your "
                           "message and will get back to you soon.\n\nIf you have anything to add, just reply "
                           "to this email.")
            messages.success(request, "Thank you for your enrollment request! We will contact you soon."
                             if msg.subject == "Course Enrollment" else
                             "Thank you for your message! We will get back to you soon.")
            return redirect("contact")
    return render(request, "pages/contact.html", {
        "form": form, "course": course, "subjects": content.CONTACT_SUBJECTS, "nav": "contact"})


def legal(request, slug):
    page = content.PAGES.get(slug)
    if page is None:
        raise Http404
    cfg = current_settings()
    body = cfg.privacy_policy if slug == "privacy-policy" else cfg.terms
    body = body.replace("info@xenex.com", "hello@xenexenterprise.pk")  # old default address
    page = dict(page, slug=slug, body=body, updated_at=cfg.legal_updated or parse_date(content.PAGES_UPDATED))
    return render(request, "pages/legal.html", {"page": page, "nav": ""})


# --------------------------------------------------------------------------- old PHP links

LEGACY = {
    "index": "home", "about": "about", "services": "services", "courses": "courses", "blog": "blog",
    "newsletter": "newsletter", "contact": "contact",
}


@require_GET
def legacy_php(request, page):
    """Redirect links to the old PHP site (e.g. service-detail.php?slug=web) to the new URLs."""
    q = request.GET
    target = None
    if page in LEGACY:
        target = reverse(LEGACY[page])
    elif page == "service-detail" and q.get("slug"):
        target = reverse("service_detail", args=[q["slug"]])
    elif page == "course-detail" and q.get("slug"):
        target = reverse("course_detail", args=[q["slug"]])
    elif page == "blog-detail" and q.get("slug"):
        target = reverse("blog_detail", args=[q["slug"]])
    elif page == "enroll":
        target = reverse("enroll_course", args=[q["course"]]) if q.get("course") else reverse("enroll")
    elif page == "service-inquiry":
        target = reverse("inquiry_service", args=[q["service"]]) if q.get("service") else reverse("inquiry")
    elif page == "newsletter-detail" and q.get("id", "").isdigit():
        issue = Newsletter.objects.filter(pk=int(q["id"])).first()
        target = issue.get_url() if issue else reverse("newsletter")
    if target is None:
        raise Http404
    return HttpResponsePermanentRedirect(target)


# --------------------------------------------------------------------------- errors, media, SEO

def not_found(request, exception=None):
    return render(request, "pages/404.html", {"nav": ""}, status=404)


def server_error(request):
    from django.template.loader import render_to_string
    try:
        html = render_to_string("pages/500.html", {"site": content.SITE})  # no database use on the error page
    except Exception:
        html = "<h1>Something went wrong</h1><p>Please try again in a moment.</p>"
    return HttpResponse(html, status=500)


def media(request, path):
    """Serve uploaded files: from the repo's media/ folder, else from the database."""
    from django.conf import settings
    from django.views.static import serve

    from .models import StoredFile

    if path.replace("\\", "/").lstrip("/").startswith("private/") or ".." in path:
        raise Http404
    try:
        resp = serve(request, path, document_root=settings.MEDIA_ROOT)
    except Http404:
        obj = StoredFile.objects.filter(name=path).only("content", "content_type").first()
        if obj is None:
            raise
        resp = HttpResponse(bytes(obj.content), content_type=obj.content_type or "application/octet-stream")
    resp["Cache-Control"] = "public, max-age=86400"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


def _is_secondary_host(request):
    """True when SITE_URL names the main domain and this request came in on another host
    (for example a *.vercel.app preview). Those copies are kept out of search results."""
    from urllib.parse import urlsplit
    from .seo import base_url
    import os
    if not os.environ.get("SITE_URL"):
        return False
    return urlsplit(base_url(request)).netloc.lower() != request.get_host().lower()


def robots_txt(request):
    from .seo import base_url
    if _is_secondary_host(request):
        lines = ["User-agent: *", "Disallow: /", ""]
    else:
        lines = ["User-agent: *", "Allow: /", "Disallow: /admin/", "Disallow: /dashboard/",
                 "Disallow: /academy/checkout/", "Disallow: /academy/orders/", "Disallow: /academy/account/",
                 "Disallow: /academy/login/", "Disallow: /academy/password-reset/", "Disallow: /*?preview=",
                 "", f"Sitemap: {base_url(request)}/sitemap.xml", ""]
    resp = HttpResponse("\n".join(lines), content_type="text/plain")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp


def llms_txt(request):
    """Plain-text summary for AI search engines and assistants (llmstxt.org)."""
    from .seo import base_url, improve_site
    root = base_url(request)
    site = improve_site(current_settings().as_site())
    out = [f"# {site['company_name']}", "", f"> {site['seo_description']}", "",
           f"Contact: {site['email']} | {site['phone']} | {site['location']}", "", "## Services"]
    out += [f"- [{s.name}]({root}{s.get_url()}): {s.description}" for s in Service.public()]
    out += ["", "## Learn", f"- [Xenex Academy]({root}{reverse('academy:dashboard')}): online video courses with verifiable certificates",
            f"- [Courses]({root}{reverse('courses')})", "", "## Company",
            f"- [About]({root}{reverse('about')})", f"- [Blog]({root}{reverse('blog')})",
            f"- [Contact]({root}{reverse('contact')})", f"- [Start a project]({root}{reverse('inquiry')})", ""]
    resp = HttpResponse("\n".join(out), content_type="text/plain; charset=utf-8")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp


def sitemap_xml(request):
    """Public pages and published records only, with last-modified dates. Admin routes are never listed."""
    from django.utils.html import escape
    from .seo import base_url
    base = base_url(request)

    def day(dt):
        return dt.date().isoformat() if dt else ""

    entries = [(reverse(n), "") for n in ("home", "about", "services", "courses", "blog", "newsletter", "contact",
                                         "inquiry", "privacy", "terms")]
    entries += [(s.get_url(), day(getattr(s, "updated_at", None))) for s in Service.public()]
    entries += [(c.get_url(), day(getattr(c, "updated_at", None))) for c in Course.public()]
    entries += [(reverse("academy:dashboard"), ""), (reverse("academy:register"), "")]
    entries += [(reverse("academy:course", args=[c.slug]), day(getattr(c, "updated_at", None)))
                for c in Course.public().filter(sell_online=True)]
    entries += [(p.get_url(), day(p.updated_at)) for p in BlogPost.public()]
    entries += [(n.get_url(), day(getattr(n, "updated_at", None))) for n in Newsletter.public()]
    seen, body = set(), []
    for u, lm in entries:
        if u in seen:
            continue
        seen.add(u)
        body.append(f"<url><loc>{escape(base + u)}</loc>" + (f"<lastmod>{lm}</lastmod>" if lm else "") + "</url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{"".join(body)}</urlset>')
    resp = HttpResponse(xml, content_type="application/xml")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp
