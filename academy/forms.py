from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import PasswordResetForm

from .models import Order, StudentProfile

User = get_user_model()


class RegisterForm(forms.Form):
    full_name = forms.CharField(max_length=150, label="Full name",
                                help_text="As it should appear on your certificates")
    email = forms.EmailField(max_length=190)
    phone = forms.CharField(max_length=40, required=False)
    password1 = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm password", strip=False, widget=forms.PasswordInput)
    agree = forms.BooleanField(error_messages={"required": "Please accept the terms to create an account."})

    def clean_full_name(self):
        name = " ".join(self.cleaned_data["full_name"].split())
        if len(name) < 3:
            raise forms.ValidationError("Please enter your full name.")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists. Sign in or reset your password.")
        return email

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords don't match.")
        elif p1:
            probe = User(username=data.get("email", ""), email=data.get("email", ""),
                         first_name=data.get("full_name", ""))
            try:
                password_validation.validate_password(p1, probe)
            except forms.ValidationError as e:
                self.add_error("password1", e)
        return data

    def save(self):
        d = self.cleaned_data
        first, _, last = d["full_name"].partition(" ")
        user = User.objects.create_user(username=d["email"], email=d["email"], password=d["password1"],
                                        first_name=first[:150], last_name=last[:150])
        StudentProfile.objects.create(user=user, full_name=d["full_name"], phone=d.get("phone", ""))
        return user


class LoginForm(forms.Form):
    email = forms.EmailField(max_length=190)
    password = forms.CharField(strip=False, widget=forms.PasswordInput)
    remember = forms.BooleanField(required=False, label="Keep me signed in for 14 days")


class ProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["full_name", "phone", "city"]
        labels = {"full_name": "Full name (printed on certificates)"}


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["method", "payer_name", "transaction_id", "note"]
        labels = {"payer_name": "Account holder name", "transaction_id": "Transaction ID / reference number",
                  "note": "Anything we should know? (optional)"}
        widgets = {"note": forms.Textarea(attrs={"rows": 3, "style": "min-height:96px"})}

    def __init__(self, *args, methods=(), **kwargs):
        super().__init__(*args, **kwargs)
        allowed = [m["key"] for m in methods] + ["other"]
        self.fields["method"].choices = [(k, v) for k, v in Order.METHODS if k in allowed]
        self.fields["payer_name"].required = True
        self.fields["transaction_id"].required = True
        self.fields["note"].required = False

    def clean_transaction_id(self):
        tid = self.cleaned_data["transaction_id"].strip()
        if len(tid) < 4:
            raise forms.ValidationError("Please enter the full transaction ID from your receipt.")
        return tid


class StudentPasswordResetForm(PasswordResetForm):
    """Only student accounts can reset their password here (team members use the dashboard)."""

    def get_users(self, email):
        return (u for u in super().get_users(email) if not u.is_staff)
