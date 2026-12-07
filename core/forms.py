"""Public-facing forms: contact, service inquiry, course enrollment and newsletter sign-up."""
import re

from django import forms

from .models import ContactMessage, Course, Enrollment, Service, ServiceInquiry, Subscriber

PHONE_RE = re.compile(r"^[+\d\s\-()]{7,20}$")


def _clean_phone(value, required=False):
    value = (value or "").strip()
    if not value:
        if required:
            raise forms.ValidationError("Please enter your phone number.")
        return value
    if not PHONE_RE.match(value):
        raise forms.ValidationError("Please enter a valid phone number.")
    return value


def _clean_message(value, minimum=10):
    value = (value or "").strip()
    if len(value) < minimum:
        raise forms.ValidationError(f"Message must be at least {minimum} characters long.")
    return value


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "subject", "message"]

    def clean_phone(self):
        return _clean_phone(self.cleaned_data.get("phone"))

    def clean_message(self):
        return _clean_message(self.cleaned_data.get("message"))


class ServiceInquiryForm(forms.ModelForm):
    service = forms.ModelChoiceField(queryset=Service.objects.none(),
                                     error_messages={"required": "Please select a valid service.",
                                                     "invalid_choice": "Invalid service selected."})

    class Meta:
        model = ServiceInquiry
        fields = ["service", "name", "email", "phone", "message"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["service"].queryset = Service.public().order_by("name")

    def clean_phone(self):
        return _clean_phone(self.cleaned_data.get("phone"))

    def clean_message(self):
        return _clean_message(self.cleaned_data.get("message"))

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.service_name = obj.service.name
        if commit:
            obj.save()
        return obj


class EnrollmentForm(forms.ModelForm):
    course = forms.ModelChoiceField(queryset=Course.objects.none(),
                                    error_messages={"required": "Please select a course.",
                                                    "invalid_choice": "Invalid course selected. Please choose a valid course."})

    class Meta:
        model = Enrollment
        fields = ["course", "full_name", "father_name", "email", "phone", "whatsapp", "city", "education",
                  "experience", "learning_mode", "reason", "message"]
        error_messages = {
            "full_name": {"required": "Please enter your full name."},
            "email": {"required": "Please enter a valid email address.", "invalid": "Please enter a valid email address."},
            "reason": {"required": "Please tell us why you want to join this course."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.filter(status="active").order_by("title")
        self.fields["phone"].required = False  # checked in clean_phone for a friendlier message

    def clean_phone(self):
        return _clean_phone(self.cleaned_data.get("phone"), required=True)

    def clean_whatsapp(self):
        return _clean_phone(self.cleaned_data.get("whatsapp"))

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.course_name = obj.course.title
        if commit:
            obj.save()
        return obj


class SubscribeForm(forms.Form):
    email = forms.EmailField(max_length=190, error_messages={"required": "Please enter a valid email address.",
                                                             "invalid": "Please enter a valid email address."})

    def save(self):
        """Returns True if this is a new subscriber, False if an existing one was reactivated."""
        email = self.cleaned_data["email"].strip().lower()
        sub, created = Subscriber.objects.get_or_create(email=email)
        if not created and sub.status != "active":
            sub.status = "active"
            sub.save(update_fields=["status"])
        return created
