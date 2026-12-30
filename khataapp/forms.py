# full path: khataapp/forms.py

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
import json
import re

from .models import Party, Transaction, SupplierPayment, FieldAgent, ContactMessage
from commerce.models import Order


# ----------------- Party Form -----------------
class PartyForm(forms.ModelForm):
    multiple_aliases = forms.CharField(
        required=False,
        label=_("Multiple Alias"),
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": _("One alias per line")}),
    )
    optional_fields_data = forms.CharField(
        required=False,
        label=_("Optional Fields"),
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": _("Field name: value, one per line")}),
    )

    class Meta:
        model = Party
        fields = [
            'name',
            'party_type',
            'alias',
            'print_name',
            'party_group',
            'customer_category',
            'opening_balance',
            'previous_year_balance',
            'balance_type',
            'address',
            'address_2',
            'address_3',
            'address_4',
            'country',
            'state',
            'pincode_text',
            'dealer_type',
            'gst',
            'tin',
            'ward',
            'cst_no',
            'lst_no',
            'lbt_no',
            'ie_code',
            'mobile',
            'email',
            'whatsapp_number',
            'sms_number',
            'telephone',
            'fax',
            'contact_person',
            'transport',
            'station',
            'distance_km',
            'aadhaar_number',
            'pan',
            'bank_name',
            'upi_id',
            'bank_account_number',
            'ifsc_code',
            'swift_code',
            'credit_period',
            'enable_email_query',
            'enable_sms_query',
            'notes',
            'optional_fields',
            'aliases',
            'is_premium',
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Party name",
                    "data-kb-primary": "1",
                    "autofocus": "autofocus",
                }
            ),
            "party_type": forms.Select(attrs={"class": "form-select"}),
            "customer_category": forms.TextInput(attrs={"class": "form-control"}),
            "alias": forms.TextInput(attrs={"class": "form-control"}),
            "print_name": forms.TextInput(attrs={"class": "form-control"}),
            "party_group": forms.TextInput(attrs={"class": "form-control"}),
            "opening_balance": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "previous_year_balance": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "balance_type": forms.Select(attrs={"class": "form-select"}),
            "mobile": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Mobile number",
                    "inputmode": "tel",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Email (optional)",
                }
            ),
            "gst": forms.TextInput(
                attrs={
                    "class": "form-control text-uppercase",
                    "placeholder": "GSTIN / UIN",
                    "autocomplete": "off",
                }
            ),
            "address": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Address 1",
                }
            ),
            "address_2": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "address_3": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "address_4": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "country": forms.TextInput(attrs={"class": "form-control"}),
            "state": forms.TextInput(attrs={"class": "form-control"}),
            "pincode_text": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "PIN / postal code",
                    "inputmode": "numeric",
                }
            ),
            "dealer_type": forms.TextInput(attrs={"class": "form-control"}),
            "tin": forms.TextInput(attrs={"class": "form-control"}),
            "ward": forms.TextInput(attrs={"class": "form-control"}),
            "cst_no": forms.TextInput(attrs={"class": "form-control"}),
            "lst_no": forms.TextInput(attrs={"class": "form-control"}),
            "lbt_no": forms.TextInput(attrs={"class": "form-control"}),
            "ie_code": forms.TextInput(attrs={"class": "form-control"}),
            "whatsapp_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "WhatsApp number (optional)",
                    "inputmode": "tel",
                }
            ),
            "sms_number": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "SMS number (optional)",
                    "inputmode": "tel",
                }
            ),
            "telephone": forms.TextInput(attrs={"class": "form-control", "inputmode": "tel"}),
            "fax": forms.TextInput(attrs={"class": "form-control"}),
            "contact_person": forms.TextInput(attrs={"class": "form-control"}),
            "transport": forms.TextInput(attrs={"class": "form-control"}),
            "station": forms.TextInput(attrs={"class": "form-control"}),
            "distance_km": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "aadhaar_number": forms.TextInput(attrs={"class": "form-control", "inputmode": "numeric", "autocomplete": "off"}),
            "pan": forms.TextInput(attrs={"class": "form-control text-uppercase", "autocomplete": "off"}),
            "bank_name": forms.TextInput(attrs={"class": "form-control"}),
            "upi_id": forms.TextInput(attrs={"class": "form-control", "placeholder": "UPI ID (optional)"}),
            "bank_account_number": forms.TextInput(attrs={"class": "form-control", "autocomplete": "off"}),
            "ifsc_code": forms.TextInput(attrs={"class": "form-control text-uppercase", "autocomplete": "off"}),
            "swift_code": forms.TextInput(attrs={"class": "form-control text-uppercase", "autocomplete": "off"}),
            "credit_period": forms.NumberInput(attrs={"class": "form-control", "min": "0", "placeholder": "Credit days"}),
            "enable_email_query": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "enable_sms_query": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "optional_fields": forms.HiddenInput(),
            "aliases": forms.HiddenInput(),
            "is_premium": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        fixed_party_type = kwargs.pop("fixed_party_type", None)
        super().__init__(*args, **kwargs)
        self.fixed_party_type = fixed_party_type
        if self.instance and self.instance.pk:
            self.fields["multiple_aliases"].initial = "\n".join(self.instance.aliases or [])
            self.fields["optional_fields_data"].initial = "\n".join(
                f"{key}: {value}" for key, value in (self.instance.optional_fields or {}).items()
            )
        if fixed_party_type:
            self.fields["party_type"].initial = fixed_party_type
            self.fields["party_type"].widget = forms.HiddenInput()
        self.fields["party_type"].required = True
        self.fields["opening_balance"].label = "Opening Balance"
        self.fields["address"].label = "Address 1"
        self.fields["gst"].label = "GSTIN / UIN"
        self.fields["state"].label = "State / Place of Supply"
        self.fields["pan"].label = "IT PAN"
        self.fields["bank_account_number"].label = "Bank Account Number"
        self.fields["ifsc_code"].label = "IFSC Code"
        section_definitions = [
            ("Basic Details", "bi-person-badge", [
                "name", "party_type", "alias", "print_name", "party_group",
                "customer_category", "opening_balance", "previous_year_balance",
                "balance_type", "credit_period",
            ]),
            ("Address", "bi-geo-alt", [
                "address", "address_2", "address_3", "address_4",
                "country", "state", "pincode_text",
            ]),
            ("Business & Tax", "bi-receipt", [
                "dealer_type", "gst", "tin", "ward", "cst_no", "lst_no", "lbt_no", "ie_code",
            ]),
            ("Contact", "bi-telephone", [
                "email", "mobile", "whatsapp_number", "telephone", "fax",
                "contact_person", "transport", "station", "distance_km",
            ]),
            ("Identity", "bi-person-vcard", ["aadhaar_number", "pan"]),
            ("Banking", "bi-bank", [
                "bank_name", "bank_account_number", "ifsc_code", "swift_code", "upi_id",
            ]),
            ("Additional", "bi-three-dots", [
                "enable_email_query", "enable_sms_query", "notes",
                "multiple_aliases", "optional_fields_data", "is_premium",
            ]),
        ]
        self.sections = [
            (title, icon, [self[field_name] for field_name in field_names])
            for title, icon, field_names in section_definitions
        ]

    def clean_party_type(self):
        party_type = self.fixed_party_type or self.cleaned_data.get("party_type")
        if party_type not in {"customer", "supplier"}:
            raise ValidationError("Select Customer or Supplier.")
        return party_type

    def clean_gst(self):
        gst = (self.cleaned_data.get("gst") or "").strip().upper()
        if gst and not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", gst):
            raise ValidationError("Enter a valid 15-character GSTIN / UIN.")
        return gst

    def clean_pan(self):
        pan = (self.cleaned_data.get("pan") or "").strip().upper()
        if pan and not re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", pan):
            raise ValidationError("Enter a valid 10-character PAN.")
        return pan

    def clean_aadhaar_number(self):
        value = re.sub(r"\s+", "", self.cleaned_data.get("aadhaar_number") or "")
        if value and not re.fullmatch(r"\d{12}", value):
            raise ValidationError("Aadhaar number must contain 12 digits.")
        return value

    def clean_pincode_text(self):
        value = (self.cleaned_data.get("pincode_text") or "").strip()
        country = (self.cleaned_data.get("country") or "").strip().lower()
        if value and country in {"india", "in"} and not re.fullmatch(r"\d{6}", value):
            raise ValidationError("Enter a valid 6-digit PIN code for India.")
        return value

    def clean_ifsc_code(self):
        value = (self.cleaned_data.get("ifsc_code") or "").strip().upper()
        if value and not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", value):
            raise ValidationError("Enter a valid 11-character IFSC code.")
        return value

    def clean_swift_code(self):
        value = (self.cleaned_data.get("swift_code") or "").strip().upper()
        if value and not re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?", value):
            raise ValidationError("Enter a valid 8- or 11-character SWIFT/BIC code.")
        return value

    def clean_multiple_aliases(self):
        raw = self.cleaned_data.get("multiple_aliases") or ""
        return list(dict.fromkeys(alias.strip() for alias in raw.splitlines() if alias.strip()))

    def clean_optional_fields_data(self):
        values = {}
        raw = self.cleaned_data.get("optional_fields_data") or ""
        for line in raw.splitlines():
            if not line.strip():
                continue
            key, separator, value = line.partition(":")
            if not separator or not key.strip():
                raise ValidationError("Enter optional fields one per line as: name: value.")
            values[key.strip()[:100]] = value.strip()[:1000]
        return values

    def clean(self):
        cleaned = super().clean()
        for field_name in ("mobile", "whatsapp_number", "sms_number", "telephone"):
            value = (cleaned.get(field_name) or "").strip()
            digits = re.sub(r"\D", "", value)
            if value and (not re.fullmatch(r"[+()\d.\-\s]+", value) or not 7 <= len(digits) <= 15):
                self.add_error(field_name, "Enter a valid phone number with 7 to 15 digits.")
        for field_name in ("opening_balance", "previous_year_balance", "distance_km"):
            value = cleaned.get(field_name)
            if value is not None and value < 0:
                self.add_error(field_name, "Enter a zero or positive amount.")
        return cleaned

    def save(self, commit=True):
        party = super().save(commit=False)
        party.aliases = self.cleaned_data.get("multiple_aliases", [])
        party.optional_fields = self.cleaned_data.get("optional_fields_data", {})
        if commit:
            party.save()
            self.save_m2m()
        return party


# ----------------- Transaction Form -----------------
class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['party', 'txn_type', 'amount', 'notes']


# ----------------- User Profile (Dashboard) -----------------
class UserProfileDashboardForm(forms.ModelForm):

    class Meta:
        model = None   # set in __init__
        exclude = ["user"]

    def __init__(self, *args, **kwargs):
        from accounts.models import UserProfile   # ✅ lazy import (safe)
        self._meta.model = UserProfile
        super().__init__(*args, **kwargs)

        if self.instance and getattr(self.instance, "user", None):
            if "email" in self.fields:
                self.fields["email"].disabled = True
            if "mobile" in self.fields:
                self.fields["mobile"].disabled = True


# ----------------- User Profile Plan Change Form -----------------
def get_plan_model():
    """Lazy import of Plan model to avoid circular import"""
    from plans.models import Plan
    return Plan


class UserProfilePlanForm(forms.ModelForm):

    class Meta:
        model = None   # set in __init__
        fields = ['plan']

    def __init__(self, *args, **kwargs):
        from accounts.models import UserProfile   # ✅ lazy import
        self._meta.model = UserProfile
        super().__init__(*args, **kwargs)

        Plan = get_plan_model()
        self.fields['plan'].queryset = Plan.objects.all()


# ----------------- Contact Form -----------------
class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'mobile', 'message']


# ----------------- Supplier Payment Form -----------------
class SupplierPaymentForm(forms.ModelForm):
    class Meta:
        model = SupplierPayment
        fields = ['order', 'amount', 'payment_mode', 'reference', 'notes', 'payment_date']
        widgets = {
            'payment_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        if user:
            self.fields['order'].queryset = Order.objects.filter(
                owner=user,
                order_type='PURCHASE',
                due_amount__gt=0
            ).select_related('party')

        self.fields["order"].widget.attrs.update(
            {
                "class": "form-select form-select-lg fw-bold",
                "data-kb-primary": "1",
                "autofocus": "autofocus",
            }
        )
        self.fields["amount"].widget.attrs.update({"class": "form-control form-control-lg fw-bold"})
        self.fields["payment_mode"].widget.attrs.update({"class": "form-select form-select-lg fw-bold"})
        self.fields["reference"].widget.attrs.update({"class": "form-control form-control-lg fw-bold"})
        self.fields["payment_date"].widget.attrs.update({"class": "form-control form-control-lg fw-bold"})
        self.fields["notes"].widget.attrs.update({"class": "form-control fw-bold"})

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")
        if amount is not None and amount <= 0:
            raise forms.ValidationError("Payment amount must be greater than zero.")
        return amount

    def clean(self):
        cleaned = super().clean()
        order = cleaned.get("order")
        amount = cleaned.get("amount")
        if order and amount and amount > (order.due_amount or 0):
            raise forms.ValidationError("Payment amount cannot be greater than the outstanding amount.")
        return cleaned


# ----------------- Field Agent Form -----------------
class FieldAgentForm(forms.ModelForm):
    class Meta:
        model = FieldAgent
        fields = ["user", "role", "mobile", "assigned_parties", "is_active", "notes"]
        widgets = {
            "assigned_parties": forms.SelectMultiple(attrs={"size": 8}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        owner = kwargs.pop("owner", None)
        super().__init__(*args, **kwargs)

        User = get_user_model()
        qs = User.objects.filter(is_active=True).exclude(is_superuser=True)

        if owner:
            qs = qs.exclude(id=owner.id)
            self.fields["assigned_parties"].queryset = Party.objects.filter(owner=owner).order_by("name")

        if not (self.instance and self.instance.pk):
            qs = qs.filter(field_agent_profile__isnull=True)

        if self.instance and self.instance.pk:
            qs = qs | User.objects.filter(id=self.instance.user_id)

        self.fields["user"].queryset = qs.distinct()

        for name, field in self.fields.items():
            base = "agent-input"
            if name == "is_active":
                field.widget.attrs.update({"class": "agent-check"})
            elif name == "assigned_parties":
                field.widget.attrs.update({"class": f"{base} agent-multi", "size": 10})
            else:
                current = field.widget.attrs.get("class", "")
                field.widget.attrs["class"] = f"{current} {base}".strip()
