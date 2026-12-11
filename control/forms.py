"""Forms used by the dashboard, styled for Bootstrap 5."""
from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

MAX_UPLOAD_MB = 4  # Vercel rejects request bodies over 4.5 MB
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def style(form):
    """Add Bootstrap classes to every widget of a form."""
    for name, field in form.fields.items():
        w = field.widget
        if isinstance(w, (forms.CheckboxInput,)):
            w.attrs.setdefault("class", "form-check-input")
            w.attrs.setdefault("role", "switch")
        elif isinstance(w, (forms.Select, forms.SelectMultiple)):
            w.attrs.setdefault("class", "form-select")
        elif isinstance(w, forms.ClearableFileInput):
            w.attrs.setdefault("class", "form-control")
            w.attrs.setdefault("accept", "image/*")
        else:
            w.attrs.setdefault("class", "form-control")
        if isinstance(w, forms.Textarea):
            w.attrs.setdefault("rows", 4)
        if isinstance(w, (forms.DateTimeInput, forms.SplitDateTimeWidget)):
            pass
    return form


class DashboardModelForm(forms.ModelForm):
    """Base form for module edit pages: Bootstrap styling, HTML5 date pickers, safe image uploads."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.db import models as m
        for name, field in self.fields.items():
            mf = self._meta.model._meta.get_field(name)
            if isinstance(mf, m.DateTimeField):
                field.widget = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
                field.input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]
            elif isinstance(mf, m.DateField):
                field.widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
        for name, field in self.fields.items():  # compact text boxes that grow while typing
            if isinstance(field.widget, forms.Textarea):
                long_text = name in ("body", "content", "details", "description", "admin_notes", "message",
                                     "privacy_policy", "terms")
                field.widget.attrs.update({"rows": 6 if long_text else 3, "data-autogrow": "1"})
        if "slug" in self.fields:  # filled in from the title when left empty
            self.fields["slug"].required = False
            self.fields["slug"].label = "Web address"
            self.fields["slug"].help_text = "The last part of the page link, e.g. web-development. Leave empty to create it from the title."
        if "sort_order" in self.fields:
            self.fields["sort_order"].required = False
            self.fields["sort_order"].label = "Display order"
            self.fields["sort_order"].help_text = "Lower numbers are shown first. Leave at 0 if order doesn't matter."
        style(self)

    def _auto_slug(self, data):
        from django.utils.text import slugify
        source = next((data.get(k) for k in ("title", "name", "subject") if data.get(k)), "")
        field = self._meta.model._meta.get_field("slug")
        base = (slugify(str(source))[: field.max_length - 4] or "item").strip("-")
        if not field.unique:
            return base
        qs = self._meta.model._default_manager.all()
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        slug, n = base, 2
        while qs.filter(slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        return slug

    def clean(self):
        data = super().clean()
        if "slug" in self.fields and not data.get("slug"):
            data["slug"] = self._auto_slug(data)
        if "sort_order" in self.fields and data.get("sort_order") is None:
            data["sort_order"] = 0
        for name, value in list(data.items()):
            if hasattr(value, "content_type") and hasattr(value, "size"):
                if value.size > MAX_UPLOAD_MB * 1024 * 1024:
                    self.add_error(name, f"File is too large (max {MAX_UPLOAD_MB} MB).")
                elif getattr(value, "content_type", "") not in IMAGE_TYPES:
                    self.add_error(name, "Please upload a JPG, PNG, WebP or GIF image.")
        return data


class LoginForm(forms.Form):
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}))
    password = forms.CharField(strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style(self)


def role_choices():
    from .roles import ROLES
    return [(name, name) for name in ROLES]


class AdministratorForm(forms.ModelForm):
    role = forms.ChoiceField(choices=())
    password1 = forms.CharField(label="Password", required=False, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Repeat password", required=False, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = get_user_model()
        fields = ["username", "first_name", "last_name", "email", "is_active"]
        labels = {"is_active": "Account active (can log in)"}

    def __init__(self, *args, creating=False, allow_super=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.creating = creating
        choices = role_choices()
        if not allow_super:
            choices = [c for c in choices if c[0] != "Super Administrator"]
        self.fields["role"].choices = choices
        self.fields["email"].required = True
        if creating:
            self.fields["password1"].required = self.fields["password2"].required = True
        else:
            del self.fields["password1"], self.fields["password2"]
            from .roles import role_of
            self.fields["role"].initial = role_of(self.instance)
        style(self)

    def clean(self):
        data = super().clean()
        if self.creating:
            p1, p2 = data.get("password1"), data.get("password2")
            if p1 and p1 != p2:
                self.add_error("password2", "The two passwords don't match.")
            elif p1:
                try:
                    password_validation.validate_password(p1, self.instance)
                except ValidationError as e:
                    self.add_error("password1", e)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_staff = True
        role = self.cleaned_data["role"]
        user.is_superuser = role == "Super Administrator"
        if self.creating:
            user.set_password(self.cleaned_data["password1"])
        user.save()
        user.groups.set([Group.objects.get_or_create(name=role)[0]])
        return user


class SetPasswordForm(forms.Form):
    password1 = forms.CharField(label="New password", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Repeat new password", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        style(self)

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p1 != p2:
            self.add_error("password2", "The two passwords don't match.")
        elif p1:
            try:
                password_validation.validate_password(p1, self.user)
            except ValidationError as e:
                self.add_error("password1", e)
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ["first_name", "last_name", "email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style(self)
