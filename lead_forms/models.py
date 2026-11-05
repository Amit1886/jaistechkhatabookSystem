"""
lead_forms/models.py — Phase 8: No-Code Lead Form Builder
==========================================================
Models:
  LeadForm           — form definition (fields config, brand, routes)
  LeadFormField      — individual field (drag-drop, conditional)
  LeadFormSubmission — each submission, links to auto-created Lead
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class LeadForm(models.Model):
    """A complete lead capture form with all routing logic."""

    company    = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        related_name="lead_forms",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    campaign   = models.ForeignKey(
        "marketing.Campaign",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="lead_forms",
    )

    # Identity
    name         = models.CharField(max_length=200)
    description  = models.TextField(blank=True, default="")
    form_key     = models.UUIDField(default=uuid.uuid4, unique=True, editable=False,
                                    help_text="Public identifier for embed + QR + API")
    is_active    = models.BooleanField(default=True, db_index=True)

    # Thank-you page
    thank_you_message = models.TextField(blank=True, default="Thank you! We'll be in touch soon.")
    redirect_url   = models.URLField(blank=True, default="",
                                     help_text="Redirect here after submission (overrides thank-you message)")

    # Integrations
    whatsapp_button        = models.BooleanField(default=True,  help_text="Show 'Chat on WhatsApp' after submit")
    whatsapp_number        = models.CharField(max_length=20, blank=True, default="")
    auto_assign_to         = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="lead_forms_assigned",
        help_text="Auto-assign submitted leads to this user",
    )
    auto_assign_team       = models.CharField(max_length=100, blank=True, default="")
    auto_response_enabled  = models.BooleanField(default=True)
    auto_response_template = models.TextField(blank=True, default="",
                                               help_text="WhatsApp/SMS auto-reply text on submission")

    # Style & branding
    brand_color    = models.CharField(max_length=7, default="#2563EB")
    logo           = models.ImageField(upload_to="lead_forms/logos/", null=True, blank=True)
    background_color = models.CharField(max_length=7, default="#FFFFFF")
    custom_css     = models.TextField(blank=True, default="")

    # UTM / tracking
    track_utm      = models.BooleanField(default=True)
    webhook_url    = models.URLField(blank=True, default="",
                                     help_text="External webhook to call on each submission")

    # Stats
    submissions_count = models.PositiveIntegerField(default=0)

    created_at     = models.DateTimeField(auto_now_add=True)
    updated_at     = models.DateTimeField(auto_now=True)

    class Meta:
        ordering     = ["-created_at"]
        verbose_name = "Lead Form"

    def __str__(self):
        return self.name

    @property
    def public_url(self):
        return f"/forms/{self.form_key}/"

    @property
    def embed_code(self):
        return (
            f'<iframe src="{self.public_url}" '
            f'width="100%" height="600" frameborder="0" '
            f'style="border:none;max-width:600px;"></iframe>'
        )

    @property
    def api_endpoint(self):
        return f"/api/lead-forms/{self.form_key}/submit/"


class LeadFormField(models.Model):
    """One field inside a LeadForm — draggable, conditional."""

    class FieldType(models.TextChoices):
        TEXT        = "text",        "Text"
        EMAIL       = "email",       "Email"
        MOBILE      = "mobile",      "Mobile Number"
        PHONE       = "phone",       "Phone"
        CITY        = "city",        "City"
        STATE       = "state",       "State"
        COUNTRY     = "country",     "Country"
        COMPANY     = "company",     "Company / Business"
        REQUIREMENT = "requirement", "Requirement"
        BUDGET      = "budget",      "Budget"
        SELECT      = "select",      "Dropdown Select"
        MULTISELECT = "multiselect", "Multi-Select"
        RADIO       = "radio",       "Radio Buttons"
        CHECKBOX    = "checkbox",    "Checkbox"
        DATE        = "date",        "Date"
        DATETIME    = "datetime",    "Date & Time"
        TEXTAREA    = "textarea",    "Multi-line Text"
        FILE        = "file",        "File Upload"
        HIDDEN      = "hidden",      "Hidden Field"
        DIVIDER     = "divider",     "Section Divider"
        HEADING     = "heading",     "Heading / Label"

    form             = models.ForeignKey(LeadForm, on_delete=models.CASCADE, related_name="fields")
    label            = models.CharField(max_length=200)
    placeholder      = models.CharField(max_length=200, blank=True, default="")
    help_text        = models.CharField(max_length=300, blank=True, default="")
    field_type       = models.CharField(max_length=20, choices=FieldType.choices, default=FieldType.TEXT)
    field_name       = models.CharField(max_length=80, help_text="Internal key (snake_case). Auto-generated if blank.")
    required         = models.BooleanField(default=True)
    options          = models.JSONField(default=list, blank=True,
                                        help_text="[{label, value}] for select/radio/checkbox")
    default_value    = models.CharField(max_length=200, blank=True, default="")
    validation_regex = models.CharField(max_length=200, blank=True, default="")
    validation_error = models.CharField(max_length=200, blank=True, default="")
    conditional_logic = models.JSONField(default=dict, blank=True,
                                         help_text="{show_if: {field_name: value}}")
    order            = models.PositiveSmallIntegerField(default=0)
    created_at       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.form.name} → {self.label}"

    def save(self, *args, **kwargs):
        if not self.field_name:
            self.field_name = self.label.lower().replace(" ", "_")[:80]
        super().save(*args, **kwargs)


class LeadFormSubmission(models.Model):
    """Every submit through a public form — linked to auto-created Lead."""

    form   = models.ForeignKey(LeadForm, on_delete=models.CASCADE, related_name="submissions")
    lead   = models.ForeignKey(
        "leads.Lead",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="form_submissions",
    )

    # Submitted data
    data   = models.JSONField(default=dict, help_text="Full field → value map")

    # Attribution
    utm_source   = models.CharField(max_length=160, blank=True, default="")
    utm_medium   = models.CharField(max_length=160, blank=True, default="")
    utm_campaign = models.CharField(max_length=160, blank=True, default="")
    utm_content  = models.CharField(max_length=160, blank=True, default="")
    utm_term     = models.CharField(max_length=160, blank=True, default="")
    referrer     = models.URLField(blank=True, default="")

    # Request metadata
    ip_address   = models.GenericIPAddressField(null=True, blank=True)
    user_agent   = models.TextField(blank=True, default="")
    is_duplicate = models.BooleanField(default=False)

    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering     = ["-submitted_at"]
        verbose_name = "Form Submission"

    def __str__(self):
        return f"Submission #{self.pk} — {self.form.name}"
