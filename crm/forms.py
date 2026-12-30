from django import forms
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from crm.models import CustomerProfile

User = get_user_model()

LIFECYCLE_CHOICES = [
    ("", _("— Select Stage —")),
    ("lead", _("Lead")),
    ("prospect", _("Prospect")),
    ("active", _("Active")),
    ("customer", _("Customer")),
    ("churned", _("Churned")),
    ("suspended", _("Suspended")),
]


class CustomerCreateForm(forms.Form):
    """Create a new User + CustomerProfile in one step."""
    first_name = forms.CharField(
        max_length=150, required=True,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": _("First name")}),
    )
    last_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": _("Last name")}),
    )
    username = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": _("Auto-generated if blank")}),
    )
    company = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label=_("— Auto-assign from your account —"),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    lifecycle_stage = forms.ChoiceField(
        choices=LIFECYCLE_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from core_settings.models import CompanySettings
        if user and user.is_superuser:
            self.fields["company"].queryset = CompanySettings.objects.order_by("company_name")
            self.fields["is_staff"] = forms.BooleanField(
                required=False,
                widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
            )
        else:
            company = getattr(getattr(user, "userprofile", None), "company", None) if user else None
            self.fields["company"].queryset = CompanySettings.objects.filter(pk=getattr(company, "pk", None))
            self.fields["company"].initial = company


class CustomerUpdateForm(forms.Form):
    """Update an existing User + CustomerProfile."""
    first_name = forms.CharField(
        max_length=150, required=True,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    lifecycle_stage = forms.ChoiceField(
        choices=LIFECYCLE_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    company = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label=_("— No company —"),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, instance=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from core_settings.models import CompanySettings
        if user and user.is_superuser:
            self.fields["company"].queryset = CompanySettings.objects.order_by("company_name")
        else:
            company = getattr(getattr(user, "userprofile", None), "company", None) if user else None
            self.fields["company"].queryset = CompanySettings.objects.filter(pk=getattr(company, "pk", None))
            self.fields["company"].disabled = True
        if instance and instance.user:
            self.fields["first_name"].initial = instance.user.first_name
            self.fields["last_name"].initial = instance.user.last_name
            self.fields["lifecycle_stage"].initial = instance.lifecycle_stage
            self.fields["company"].initial = instance.company_id
