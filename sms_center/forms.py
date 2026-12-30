import re

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import SMSProviderSettings, SMSTemplate


class AutoSMSToggleForm(forms.Form):
    auto_sms_send = forms.BooleanField(required=False, label=_("Auto SMS Send"))


class SMSProviderSettingsForm(forms.ModelForm):
    """Global gateway configuration: deliberately reserved for superusers."""

    class Meta:
        model = SMSProviderSettings
        fields = ("provider", "api_key", "sender_id", "is_active")
        widgets = {"api_key": forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"})}

    def clean_api_key(self):
        value = self.cleaned_data.get("api_key", "").strip()
        # On edit, an empty value explicitly means retain the encrypted/server-side value.
        if not value and self.instance and self.instance.pk:
            return self.instance.api_key
        return value


class SMSTemplateForm(forms.ModelForm):
    """Global template editor. Tenant users receive only enabled-template visibility."""

    class Meta:
        model = SMSTemplate
        fields = ("title", "template_type", "message_text", "image_url", "enabled", "dlt_template_id")
        widgets = {"message_text": forms.Textarea(attrs={"rows": 6, "placeholder": "Use {{name}} style placeholders."})}

    def clean_message_text(self):
        value = (self.cleaned_data.get("message_text") or "").strip()
        if not value:
            raise forms.ValidationError("Message body is required.")
        # Reject malformed brace pairs while leaving supported placeholders provider-agnostic.
        if value.count("{{") != value.count("}}") or re.search(r"{{\s*}}", value):
            raise forms.ValidationError("Use complete non-empty placeholders such as {{name}}.")
        return value

