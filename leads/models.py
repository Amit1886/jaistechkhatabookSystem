from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class Lead(models.Model):
    # ------------------------------------------------------------------
    # Source choices — 23 channels covered
    # ------------------------------------------------------------------
    class Source(models.TextChoices):
        WHATSAPP         = "whatsapp",         "WhatsApp"
        WHATSAPP_CLICK   = "whatsapp_click",   "WhatsApp Click-to-Chat"
        SMS              = "sms",              "SMS"
        EMAIL            = "email",            "Email"
        FACEBOOK         = "facebook",         "Facebook Lead Ads"
        INSTAGRAM        = "instagram",        "Instagram Lead Ads"
        INSTAGRAM_DM     = "instagram_dm",     "Instagram DM"
        MESSENGER        = "messenger",        "Facebook Messenger"
        GOOGLE           = "google",           "Google Ads"
        GOOGLE_LEAD_FORM = "google_lead_form", "Google Lead Form"
        WEBSITE          = "website",          "Website"
        LANDING_PAGE     = "landing_page",     "Landing Page"
        CONTACT_FORM     = "contact_form",     "Contact Form"
        REGISTRATION     = "registration",     "Registration"
        LINKEDIN         = "linkedin",         "LinkedIn"
        YOUTUBE          = "youtube",          "YouTube"
        QR               = "qr",              "QR Code"
        PHONE            = "phone",            "Phone Call"
        REFERRAL         = "referral",         "Referral"
        CHATBOT          = "chatbot",          "Chatbot"
        AI_AGENT         = "ai_agent",         "AI Agent"
        CSV_IMPORT       = "csv_import",       "CSV Import"
        MANUAL           = "manual",           "Manual Entry"
        API              = "api",              "API"
        WEBHOOK          = "webhook",          "Webhook"

    class Status(models.TextChoices):
        NEW       = "new",       "New"
        HOT       = "hot",       "Hot"
        WARM      = "warm",      "Warm"
        COLD      = "cold",      "Cold"
        CONTACTED = "contacted", "Contacted"
        QUALIFIED = "qualified", "Qualified"
        WON       = "won",       "Won"
        LOST      = "lost",      "Lost"
        INACTIVE  = "inactive",  "Inactive"

    class LeadStage(models.TextChoices):
        AWARENESS     = "awareness",     "Awareness"
        INTEREST      = "interest",      "Interest"
        CONSIDERATION = "consideration", "Consideration"
        INTENT        = "intent",        "Intent"
        CONVERSION    = "conversion",    "Conversion"

    class ConversionStatus(models.TextChoices):
        PENDING   = "pending",   "Pending"
        CONVERTED = "converted", "Converted"
        FAILED    = "failed",    "Failed"

    # ------------------------------------------------------------------
    # Relations
    # ------------------------------------------------------------------
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="leads",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="leads_created",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="leads_assigned",
        db_index=True,
    )

    # ------------------------------------------------------------------
    # Contact info
    # ------------------------------------------------------------------
    name            = models.CharField(max_length=160, blank=True, default="")
    mobile          = models.CharField(max_length=20,  blank=True, default="", db_index=True)
    whatsapp_number = models.CharField(max_length=20,  blank=True, default="", db_index=True,
                                       help_text="WhatsApp number if different from mobile (used for dedup)")
    email           = models.EmailField(blank=True, default="")
    company_name    = models.CharField(max_length=180, blank=True, default="")
    city            = models.CharField(max_length=100, blank=True, default="")
    state           = models.CharField(max_length=100, blank=True, default="")
    country         = models.CharField(max_length=100, blank=True, default="")

    # ------------------------------------------------------------------
    # Campaign & CRM linkage
    # ------------------------------------------------------------------
    campaign = models.ForeignKey(
        "marketing.Campaign",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="leads",
        help_text="Which campaign generated this lead (for ROI tracking)",
    )
    crm_customer = models.ForeignKey(
        "crm.CustomerProfile",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="leads",
        help_text="Linked CRM CustomerProfile (set after lead is promoted)",
    )

    # ------------------------------------------------------------------
    # Classification & routing
    # ------------------------------------------------------------------
    source          = models.CharField(max_length=30, choices=Source.choices,           default=Source.MANUAL,            db_index=True)
    status          = models.CharField(max_length=20, choices=Status.choices,           default=Status.NEW,               db_index=True)
    lead_stage      = models.CharField(max_length=20, choices=LeadStage.choices,        default=LeadStage.AWARENESS,      db_index=True,
                                       help_text="Funnel stage (awareness → conversion)")
    conversion_status = models.CharField(max_length=20, choices=ConversionStatus.choices, default=ConversionStatus.PENDING, db_index=True)
    score           = models.IntegerField(default=0, db_index=True)
    priority        = models.CharField(max_length=20, default="normal", db_index=True)
    assigned_team   = models.CharField(max_length=100, blank=True, default="",
                                       help_text="Sales team or department this lead is routed to")

    # ------------------------------------------------------------------
    # Attribution / tracking
    # ------------------------------------------------------------------
    source_platform = models.CharField(max_length=60,  blank=True, default="")
    ad_set          = models.CharField(max_length=160, blank=True, default="")
    ad              = models.CharField(max_length=160, blank=True, default="")
    keyword         = models.CharField(max_length=160, blank=True, default="")
    landing_page    = models.URLField(blank=True, default="")
    utm_source      = models.CharField(max_length=160, blank=True, default="")
    utm_medium      = models.CharField(max_length=160, blank=True, default="")
    utm_campaign    = models.CharField(max_length=160, blank=True, default="")
    utm_term        = models.CharField(max_length=160, blank=True, default="")
    utm_content     = models.CharField(max_length=160, blank=True, default="")
    first_touch     = models.JSONField(default=dict, blank=True)
    last_touch      = models.JSONField(default=dict, blank=True)

    # ------------------------------------------------------------------
    # Preferences / metadata
    # ------------------------------------------------------------------
    tags                      = models.JSONField(default=list, blank=True)
    consent                   = models.BooleanField(default=False)
    communication_preferences = models.JSONField(default=dict, blank=True)
    external_id               = models.CharField(max_length=160, blank=True, default="", db_index=True)
    interaction_count         = models.PositiveIntegerField(default=0)
    pincode_text              = models.CharField(max_length=12, blank=True, default="")
    pincode = models.ForeignKey(
        "location.Pincode",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="leads",
    )
    metadata = models.JSONField(default=dict, blank=True)

    # ------------------------------------------------------------------
    # Timestamps
    # ------------------------------------------------------------------
    next_followup_at  = models.DateTimeField(null=True, blank=True, db_index=True)
    last_contacted_at = models.DateTimeField(null=True, blank=True)
    is_archived       = models.BooleanField(default=False, db_index=True)
    archived_at       = models.DateTimeField(null=True, blank=True)
    archived_by       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads_archived",
    )
    crm_sync_status   = models.CharField(max_length=20, default="pending", db_index=True)
    crm_sync_attempts = models.PositiveSmallIntegerField(default=0)
    crm_sync_last_error = models.TextField(blank=True, default="")
    crm_sync_at       = models.DateTimeField(null=True, blank=True)
    created_at        = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at        = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status", "created_at"]),
            models.Index(fields=["company", "assigned_to", "status"]),
            models.Index(fields=["mobile"]),
            models.Index(fields=["whatsapp_number"]),
            models.Index(fields=["company", "external_id"]),
            models.Index(fields=["company", "lead_stage"]),
            models.Index(fields=["company", "is_archived", "created_at"]),
            models.Index(fields=["company", "crm_sync_status"]),
        ]

    def touch_contacted(self):
        self.last_contacted_at = timezone.now()
        self.save(update_fields=["last_contacted_at", "updated_at"])

    def __str__(self) -> str:
        return f"{self.name or self.mobile} ({self.status})"


class LeadActivity(models.Model):
    lead         = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="activities")
    actor        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    activity_type = models.CharField(max_length=40, default="note", db_index=True)
    note         = models.TextField(blank=True, default="")
    payload      = models.JSONField(default=dict, blank=True)
    created_at   = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["lead", "created_at"])]

    def __str__(self) -> str:
        return f"{self.activity_type} on Lead#{self.lead_id}"


# ---------------------------------------------------------------------------
# Phase 3 — Per-company duplicate detection configuration
# ---------------------------------------------------------------------------
class LeadDuplicateRule(models.Model):
    """
    Admin-configurable duplicate detection rules per company.
    If no rule exists for a company, the system uses safe defaults
    (check mobile + email + whatsapp).
    """
    company = models.OneToOneField(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        related_name="lead_duplicate_rule",
        help_text="Company this rule applies to",
    )
    is_active         = models.BooleanField(default=True, help_text="Disable to allow all leads through without dedup")

    # --- Which fields to check ---
    check_mobile      = models.BooleanField(default=True,  help_text="Treat same mobile as duplicate")
    check_email       = models.BooleanField(default=True,  help_text="Treat same email as duplicate")
    check_whatsapp    = models.BooleanField(default=True,  help_text="Treat same WhatsApp number as duplicate")
    check_external_id = models.BooleanField(default=True,  help_text="Treat same external_id as duplicate")
    check_crm_customer = models.BooleanField(default=True, help_text="Check if a CRM customer already exists with same contact")

    # --- Scope ---
    check_open_lead_only = models.BooleanField(
        default=False,
        help_text="If True, only match leads that are NOT won/lost (allow re-entry for closed leads)",
    )
    dedup_window_days = models.PositiveIntegerField(
        default=0,
        help_text="Only match leads created within this many days (0 = no time limit, always match)",
    )

    # --- Action on duplicate ---
    auto_merge        = models.BooleanField(default=True,  help_text="Automatically merge duplicate (recommended)")
    notify_on_merge   = models.BooleanField(default=False, help_text="Send notification when a duplicate is merged")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Lead Duplicate Rule"
        verbose_name_plural = "Lead Duplicate Rules"

    def __str__(self) -> str:
        return f"DupRule for {self.company}"
