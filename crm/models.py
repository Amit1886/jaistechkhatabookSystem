from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class CustomerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="crm_profile")
    party = models.OneToOneField(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_profile",
    )
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="crm_customers",
    )
    last_contacted_at = models.DateTimeField(null=True, blank=True)
    lifecycle_stage = models.CharField(max_length=50, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return f"{self.user_id}:{self.lifecycle_stage}"


class CustomerNote(models.Model):
    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class CallLog(models.Model):
    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="call_logs")
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    direction = models.CharField(max_length=10, choices=(("outbound", "Outbound"), ("inbound", "Inbound")))
    duration_seconds = models.PositiveIntegerField(default=0)
    outcome = models.CharField(max_length=80, blank=True, default="")
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class FollowUp(models.Model):
    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="followups")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=160)
    due_at = models.DateTimeField(db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def mark_done(self):
        if not self.completed_at:
            self.completed_at = timezone.now()
            self.save(update_fields=["completed_at"])


class Pipeline(models.Model):
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="pipelines",
    )
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Pipeline"
        verbose_name_plural = "Pipelines"

    def __str__(self) -> str:
        return self.name


class PipelineStage(models.Model):
    pipeline = models.ForeignKey(Pipeline, on_delete=models.CASCADE, related_name="stages")
    name = models.CharField(max_length=120)
    color = models.CharField(max_length=7, default="#8b5cf6")
    probability = models.PositiveIntegerField(default=0, help_text="Win probability percentage (0-100)")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "Pipeline Stage"
        verbose_name_plural = "Pipeline Stages"

    def __str__(self) -> str:
        return f"{self.pipeline.name} > {self.name}"


class Deal(models.Model):
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="deals",
    )
    pipeline = models.ForeignKey(Pipeline, on_delete=models.CASCADE, related_name="deals")
    stage = models.ForeignKey(PipelineStage, on_delete=models.CASCADE, related_name="deals")
    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="deals")
    title = models.CharField(max_length=220)
    description = models.TextField(blank=True, default="")
    value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    currency = models.CharField(max_length=10, default="INR")
    expected_close_date = models.DateField(null=True, blank=True)
    is_won = models.BooleanField(default=False)
    is_lost = models.BooleanField(default=False)
    lost_reason = models.CharField(max_length=200, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Deal"
        verbose_name_plural = "Deals"

    def __str__(self) -> str:
        return f"{self.title} ({self.value})"


class LocalShop(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        DEMO = "demo", "Demo given"
        CONVERTED = "converted", "Converted"
        LOST = "lost", "Lost"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="local_shops")
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="local_shops_assigned")
    company = models.ForeignKey("core_settings.CompanySettings", on_delete=models.CASCADE, null=True, blank=True, related_name="local_shops")

    shop_name = models.CharField(max_length=180)
    owner_name = models.CharField(max_length=160, blank=True, default="")
    mobile = models.CharField(max_length=20, db_index=True)
    category = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    referral_code = models.CharField(max_length=40, blank=True, default="")

    metadata = models.JSONField(default=dict, blank=True)
    trial_expires_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "status", "created_at"], name="ls_owner_status_idx"),
            models.Index(fields=["agent", "status"], name="ls_agent_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.shop_name} ({self.mobile})"


class LeadConversion(models.Model):
    """
    Tracks every Lead that was converted to a Deal (won).
    Enables full-funnel ROI calculation:
        Campaign spend → Leads generated → Deals won → Revenue
    """

    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversions",
    )
    customer = models.ForeignKey(
        CustomerProfile,
        on_delete=models.CASCADE,
        related_name="conversions",
    )
    deal = models.ForeignKey(
        Deal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversions",
    )
    campaign = models.ForeignKey(
        "marketing.Campaign",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversions",
        help_text="The originating campaign for ROI attribution",
    )
    converted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    revenue = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
        help_text="Revenue recognised at conversion (deal value)",
    )
    roi_data = models.JSONField(
        default=dict, blank=True,
        help_text="Raw ROI snapshot: spend, impressions, clicks, revenue etc.",
    )

    class Meta:
        ordering = ["-converted_at"]
        indexes = [
            models.Index(fields=["campaign", "converted_at"], name="lc_campaign_dt_idx"),
            models.Index(fields=["customer", "converted_at"], name="lc_customer_dt_idx"),
        ]
        verbose_name = "Lead Conversion"
        verbose_name_plural = "Lead Conversions"

    def __str__(self) -> str:
        return f"Conversion #{self.pk}: {self.customer_id} ← {self.campaign_id or 'manual'}"


class CRMInteraction(models.Model):
    """Auditable customer communication, scheduling and meeting timeline."""
    class Channel(models.TextChoices):
        NOTE = "note", "Note"
        EMAIL = "email", "Email"
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"
        SOCIAL = "social", "Social message"
        CALL = "call", "Call"
        VIDEO = "video", "Video call"
        MEETING = "meeting", "Meeting"

    customer = models.ForeignKey(CustomerProfile, on_delete=models.CASCADE, related_name="interactions")
    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="crm_interactions")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="crm_interactions")
    channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.NOTE, db_index=True)
    subject = models.CharField(max_length=200, blank=True, default="")
    body = models.TextField(blank=True, default="")
    scheduled_at = models.DateTimeField(null=True, blank=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, default="logged", db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["customer", "channel", "created_at"])]

    def __str__(self):
        return f"{self.customer_id} {self.channel}: {self.subject[:40]}"