"""
marketing/models.py — Phase 4+5 Enterprise Ad Management
==========================================================
Models:
  Campaign            — multi-platform campaign (upgraded)
  CampaignMetrics     — daily performance snapshot (18 KPIs)
  AdSet               — ad-group inside a campaign (targeting + budget)
  AdCreative          — individual ad (creative + copy + CTA)
  QRCode              — QR code for campaigns/agents
  CampaignMessage     — per-recipient message tracking
  CreativeAsset       — image/reel/gif asset library
  LeadForm            — public capture form
  IntegrationConnection — platform API connection metadata
"""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


# ─── Campaign ─────────────────────────────────────────────────────────────────

class Campaign(models.Model):

    class Channel(models.TextChoices):
        WHATSAPP  = "whatsapp",  "WhatsApp"
        SMS       = "sms",       "SMS"
        EMAIL     = "email",     "Email"
        FACEBOOK  = "facebook",  "Facebook Ads"
        INSTAGRAM = "instagram", "Instagram Ads"
        GOOGLE    = "google",    "Google Ads"
        YOUTUBE   = "youtube",   "YouTube Ads"
        LINKEDIN  = "linkedin",  "LinkedIn Ads"
        OTT       = "ott",       "OTT Ads"
        OTHER     = "other",     "Other"

    class Status(models.TextChoices):
        DRAFT      = "draft",      "Draft"
        SCHEDULED  = "scheduled",  "Scheduled"
        RUNNING    = "running",    "Running"
        PAUSED     = "paused",     "Paused"
        COMPLETED  = "completed",  "Completed"
        FAILED     = "failed",     "Failed"
        CANCELLED  = "cancelled",  "Cancelled"

    class Objective(models.TextChoices):
        LEAD_GENERATION = "lead_generation", "Lead Generation"
        TRAFFIC         = "traffic",         "Traffic"
        AWARENESS       = "awareness",       "Brand Awareness"
        CONVERSIONS     = "conversions",     "Conversions"
        APP_INSTALLS    = "app_installs",    "App Installs"
        ENGAGEMENT      = "engagement",      "Engagement"
        VIDEO_VIEWS     = "video_views",     "Video Views"
        RETARGETING     = "retargeting",     "Retargeting"

    company    = models.ForeignKey("core_settings.CompanySettings", on_delete=models.CASCADE, null=True, blank=True, related_name="campaigns")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="campaigns_created")

    # Core identification
    name      = models.CharField(max_length=140)
    channel   = models.CharField(max_length=20, choices=Channel.choices, db_index=True)
    status    = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    objective = models.CharField(max_length=30, choices=Objective.choices, default=Objective.LEAD_GENERATION, db_index=True)

    # Audience targeting
    audience  = models.JSONField(default=dict, blank=True, help_text="Filter definition for audience selection.")
    pincodes  = models.JSONField(default=list, blank=True, help_text="Hyperlocal targeting (list of pincodes)")
    language  = models.CharField(max_length=16, default="auto", help_text="auto / hi / en / hi-en")

    # Budget
    budget_daily  = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    budget_total  = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Campaign lifetime budget")
    budget_spent  = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    optimize_goal = models.CharField(max_length=40, blank=True, default="", help_text="cpa / ctr / conversions")

    # Creative / AI
    ai_prompt      = models.TextField(blank=True, default="")
    ad_copy        = models.TextField(blank=True, default="")
    ai_creative_url = models.URLField(blank=True, default="")

    # Timing
    scheduled_at = models.DateTimeField(null=True, blank=True, db_index=True)
    started_at   = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    last_error   = models.TextField(blank=True, default="")

    # Message counters
    recipients_total  = models.PositiveIntegerField(default=0)
    recipients_sent   = models.PositiveIntegerField(default=0)
    recipients_failed = models.PositiveIntegerField(default=0)

    # Extra
    metadata   = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["company", "status", "scheduled_at"]),
            models.Index(fields=["company", "channel", "status"]),
            models.Index(fields=["company", "objective"]),
        ]

    # ── state machine helpers ──────────────────────────────────────────────────

    def mark_running(self):
        if self.status != self.Status.RUNNING:
            self.status = self.Status.RUNNING
            self.started_at = timezone.now()
            self.save(update_fields=["status", "started_at", "updated_at"])

    def mark_paused(self):
        self.status = self.Status.PAUSED
        self.save(update_fields=["status", "updated_at"])

    def mark_completed(self):
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at", "updated_at"])

    def mark_failed(self, error: str):
        self.status = self.Status.FAILED
        self.last_error = (error or "")[:2000]
        self.save(update_fields=["status", "last_error", "updated_at"])

    def __str__(self) -> str:
        return f"{self.name} ({self.channel})"


# ─── CampaignMetrics ──────────────────────────────────────────────────────────

class CampaignMetrics(models.Model):
    """
    Daily performance snapshot for a Campaign.
    One row per (campaign × date × platform_account).
    Enables time-series analytics and ROAS tracking.
    """
    campaign        = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="metrics")
    date            = models.DateField(db_index=True, help_text="Date this snapshot covers")
    platform_account= models.CharField(max_length=120, blank=True, default="", help_text="e.g. FB Account 123")

    # Reach & engagement
    impressions      = models.PositiveBigIntegerField(default=0)
    reach            = models.PositiveBigIntegerField(default=0)
    clicks           = models.PositiveBigIntegerField(default=0)
    video_views      = models.PositiveBigIntegerField(default=0)
    engagement       = models.PositiveBigIntegerField(default=0)

    # Spend
    spend            = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    # Lead funnel
    leads            = models.PositiveIntegerField(default=0)
    qualified_leads  = models.PositiveIntegerField(default=0)
    opportunities    = models.PositiveIntegerField(default=0)
    customers        = models.PositiveIntegerField(default=0)

    # Revenue
    revenue          = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    # Computed (can also be read as properties)
    ctr              = models.DecimalField(max_digits=8, decimal_places=4, default=0, help_text="Click-through rate %")
    cpc              = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost per click")
    cpl              = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost per lead")
    cpa              = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Cost per acquisition")
    roas             = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Return on ad spend")
    conversion_rate  = models.DecimalField(max_digits=8, decimal_places=4, default=0, help_text="Lead→Customer %")

    # Sync metadata
    synced_at        = models.DateTimeField(auto_now=True)
    raw_provider_data = models.JSONField(default=dict, blank=True, help_text="Raw API response stored for audit")

    class Meta:
        ordering                 = ["-date"]
        unique_together          = [("campaign", "date", "platform_account")]
        indexes                  = [
            models.Index(fields=["campaign", "date"]),
            models.Index(fields=["date"]),
        ]

    def recompute(self):
        """Re-derive computed metrics from base numbers."""
        if self.clicks and self.impressions:
            self.ctr = round(self.clicks / self.impressions * 100, 4)
        if self.clicks and self.spend:
            self.cpc = round(self.spend / self.clicks, 2)
        if self.leads and self.spend:
            self.cpl = round(self.spend / self.leads, 2)
        if self.customers and self.spend:
            self.cpa = round(self.spend / self.customers, 2)
        if self.spend and self.revenue:
            self.roas = round(self.revenue / self.spend, 2)
        if self.leads and self.customers:
            self.conversion_rate = round(self.customers / self.leads * 100, 4)

    def __str__(self) -> str:
        return f"{self.campaign.name} | {self.date}"


# ─── AdSet ────────────────────────────────────────────────────────────────────

class AdSet(models.Model):
    """
    An Ad Set / Ad Group inside a Campaign.
    Contains targeting parameters, budget slice, and scheduling.
    """

    class Status(models.TextChoices):
        DRAFT     = "draft",     "Draft"
        ACTIVE    = "active",    "Active"
        PAUSED    = "paused",    "Paused"
        COMPLETED = "completed", "Completed"
        FAILED    = "failed",    "Failed"

    class OptimizationGoal(models.TextChoices):
        LEAD_GENERATION  = "lead_generation",  "Lead Generation"
        LINK_CLICKS      = "link_clicks",      "Link Clicks"
        IMPRESSIONS      = "impressions",      "Impressions"
        REACH            = "reach",            "Reach"
        CONVERSIONS      = "conversions",      "Conversions"
        APP_EVENTS       = "app_events",       "App Events"

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="ad_sets")
    name     = models.CharField(max_length=140)
    status   = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)

    # Targeting
    location         = models.JSONField(default=list, blank=True, help_text="List of city/state/country strings or geo codes")
    age_min          = models.PositiveSmallIntegerField(default=18)
    age_max          = models.PositiveSmallIntegerField(default=65)
    gender           = models.CharField(max_length=10, blank=True, default="all", help_text="all / male / female")
    interests        = models.JSONField(default=list, blank=True, help_text="List of interest keywords or FB interest IDs")
    custom_audiences = models.JSONField(default=list, blank=True, help_text="Custom audience / lookalike IDs")
    devices          = models.JSONField(default=list, blank=True, help_text="mobile / desktop / tablet")
    languages        = models.JSONField(default=list, blank=True)
    placement        = models.JSONField(default=list, blank=True, help_text="feed / stories / reels / search / youtube")

    # Budget & schedule
    budget_daily = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    budget_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    start_date   = models.DateField(null=True, blank=True)
    end_date     = models.DateField(null=True, blank=True)

    # Optimization
    optimization_goal = models.CharField(max_length=30, choices=OptimizationGoal.choices, default=OptimizationGoal.LEAD_GENERATION)
    bid_strategy      = models.CharField(max_length=30, blank=True, default="lowest_cost", help_text="lowest_cost / target_cpa / manual_cpc")
    bid_amount        = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    # External reference
    external_id = models.CharField(max_length=120, blank=True, default="", help_text="Platform Ad Set ID (e.g. FB Ad Set ID)")
    metadata    = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [models.Index(fields=["campaign", "status"])]

    def __str__(self) -> str:
        return f"{self.campaign.name} › {self.name}"


# ─── AdCreative ───────────────────────────────────────────────────────────────

class AdCreative(models.Model):
    """
    A single ad variant inside an AdSet.
    Stores copy, creative asset, CTA, landing page, and tracking params.
    """

    class Status(models.TextChoices):
        DRAFT     = "draft",     "Draft"
        REVIEW    = "review",    "In Review"
        APPROVED  = "approved",  "Approved"
        REJECTED  = "rejected",  "Rejected"
        ACTIVE    = "active",    "Active"
        PAUSED    = "paused",    "Paused"

    class CTA(models.TextChoices):
        LEARN_MORE       = "learn_more",       "Learn More"
        SIGN_UP          = "sign_up",          "Sign Up"
        GET_QUOTE        = "get_quote",        "Get Quote"
        CONTACT_US       = "contact_us",       "Contact Us"
        BOOK_NOW         = "book_now",         "Book Now"
        SHOP_NOW         = "shop_now",         "Shop Now"
        DOWNLOAD         = "download",         "Download"
        WATCH_MORE       = "watch_more",       "Watch More"
        APPLY_NOW        = "apply_now",        "Apply Now"
        GET_DIRECTIONS   = "get_directions",   "Get Directions"
        CALL_NOW         = "call_now",         "Call Now"
        WHATSAPP_MESSAGE = "whatsapp_message", "WhatsApp Message"

    ad_set         = models.ForeignKey(AdSet, on_delete=models.CASCADE, related_name="creatives")
    creative_asset = models.ForeignKey("CreativeAsset", on_delete=models.SET_NULL, null=True, blank=True, related_name="ad_creatives")
    lead_form      = models.ForeignKey("LeadForm", on_delete=models.SET_NULL, null=True, blank=True, related_name="ad_creatives")

    name          = models.CharField(max_length=140, blank=True, default="")
    headline      = models.CharField(max_length=255)
    primary_text  = models.TextField(blank=True, default="")
    description   = models.CharField(max_length=255, blank=True, default="")
    cta           = models.CharField(max_length=30, choices=CTA.choices, default=CTA.LEARN_MORE)
    landing_page  = models.URLField(blank=True, default="")
    display_url   = models.URLField(blank=True, default="")

    # UTM / tracking
    utm_source   = models.CharField(max_length=80, blank=True, default="")
    utm_medium   = models.CharField(max_length=80, blank=True, default="")
    utm_campaign = models.CharField(max_length=80, blank=True, default="")
    utm_term     = models.CharField(max_length=80, blank=True, default="")
    utm_content  = models.CharField(max_length=80, blank=True, default="")
    tracking_params = models.JSONField(default=dict, blank=True)

    # Platform
    status       = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    preview_url  = models.URLField(blank=True, default="")
    external_id  = models.CharField(max_length=120, blank=True, default="", help_text="Platform Ad ID")
    rejection_reason = models.TextField(blank=True, default="")
    metadata     = models.JSONField(default=dict, blank=True)

    created_at   = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [models.Index(fields=["ad_set", "status"])]

    def __str__(self) -> str:
        return f"{self.ad_set} › {self.headline[:50]}"

    @property
    def full_tracking_url(self) -> str:
        """Build UTM-tagged landing page URL."""
        if not self.landing_page:
            return ""
        params = {}
        for key in ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"):
            val = getattr(self, key, "")
            if val:
                params[key] = val
        if not params:
            return self.landing_page
        from urllib.parse import urlencode, urlparse, urlunparse, parse_qs, urlencode as ue
        from urllib.parse import urlencode
        sep = "&" if "?" in self.landing_page else "?"
        return f"{self.landing_page}{sep}{urlencode(params)}"


# ─── QRCode ───────────────────────────────────────────────────────────────────

class QRCode(models.Model):
    class Kind(models.TextChoices):
        AGENT    = "agent",    "Agent QR"
        CAMPAIGN = "campaign", "Campaign QR"
        PRODUCT  = "product",  "Product QR"

    agent       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="marketing_qrcodes")
    campaign    = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="qrcodes")
    kind        = models.CharField(max_length=20, choices=Kind.choices, default=Kind.CAMPAIGN, db_index=True)
    target_url  = models.URLField(blank=True, default="")
    scan_count  = models.IntegerField(default=0)
    last_scanned_at = models.DateTimeField(null=True, blank=True)
    metadata    = models.JSONField(default=dict, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at  = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["kind", "created_at"], name="qr_kind_dt_idx"),
            models.Index(fields=["agent", "created_at"], name="qr_agent_dt_idx"),
        ]

    def bump_scan(self):
        self.scan_count += 1
        self.last_scanned_at = timezone.now()
        self.save(update_fields=["scan_count", "last_scanned_at", "updated_at"])


# ─── CampaignMessage ──────────────────────────────────────────────────────────

class CampaignMessage(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT    = "sent",    "Sent"
        FAILED  = "failed",  "Failed"

    campaign     = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="messages")
    lead         = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="campaign_messages")
    user         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="campaign_messages")
    destination  = models.CharField(max_length=120, blank=True, default="")
    payload      = models.JSONField(default=dict, blank=True)
    status       = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    provider_ref = models.CharField(max_length=120, blank=True, default="")
    last_error   = models.TextField(blank=True, default="")
    created_at   = models.DateTimeField(auto_now_add=True, db_index=True)
    sent_at      = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["campaign", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]


# ─── CreativeAsset ────────────────────────────────────────────────────────────

class CreativeAsset(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image", "Image"
        REEL  = "reel",  "Reel/Video"
        GIF   = "gif",   "Reel GIF"

    vendor     = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="creative_assets")
    product    = models.ForeignKey("products.Product", on_delete=models.SET_NULL, null=True, blank=True, related_name="creative_assets")
    kind       = models.CharField(max_length=20, choices=Kind.choices, db_index=True, default=Kind.IMAGE)
    title      = models.CharField(max_length=160, blank=True, default="")
    caption    = models.TextField(blank=True, default="")
    file       = models.FileField(upload_to="creative_assets/", blank=True, null=True)
    source_url = models.URLField(blank=True, default="")
    template   = models.CharField(max_length=60, blank=True, default="")
    metadata   = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [models.Index(fields=["vendor", "kind", "created_at"])]

    def __str__(self) -> str:
        return f"{self.vendor_id}:{self.kind}:{self.title or self.product_id or self.id}"

    @property
    def asset_url(self) -> str:
        try:
            if self.file and hasattr(self.file, "url"):
                return str(self.file.url)
        except Exception:
            pass
        return self.source_url or "/static/images/placeholder.png"


# ─── PaidAdRun ────────────────────────────────────────────────────────────────

class PaidAdRun(models.Model):
    class Status(models.TextChoices):
        QUEUED    = "queued",    "Queued"
        RUNNING   = "running",   "Running"
        COMPLETED = "completed", "Completed"
        FAILED    = "failed",    "Failed"
        CANCELLED = "cancelled", "Cancelled"

    campaign     = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="paid_runs")
    vendor       = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="paid_ad_runs")
    channel      = models.CharField(max_length=20, choices=Campaign.Channel.choices, db_index=True)
    status       = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    budget_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    budget_spent = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    impressions  = models.PositiveIntegerField(default=0)
    clicks       = models.PositiveIntegerField(default=0)
    conversions  = models.PositiveIntegerField(default=0)
    provider_ref = models.CharField(max_length=140, blank=True, default="")
    last_error   = models.TextField(blank=True, default="")
    metadata     = models.JSONField(default=dict, blank=True)
    queued_at    = models.DateTimeField(auto_now_add=True, db_index=True)
    started_at   = models.DateTimeField(null=True, blank=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at   = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-queued_at"]
        indexes  = [
            models.Index(fields=["vendor", "status", "queued_at"]),
            models.Index(fields=["channel", "status", "queued_at"]),
        ]

    def mark_running(self):
        if self.status != self.Status.RUNNING:
            self.status = self.Status.RUNNING
            self.started_at = timezone.now()
            self.save(update_fields=["status", "started_at", "updated_at"])

    def mark_completed(self):
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at", "updated_at"])

    def mark_failed(self, error: str):
        self.status = self.Status.FAILED
        self.last_error = (error or "")[:2000]
        self.save(update_fields=["status", "last_error", "updated_at"])


# ─── LeadForm ─────────────────────────────────────────────────────────────────

class LeadForm(models.Model):
    """Public, database-backed capture form feeding the unified lead pipeline."""
    company           = models.ForeignKey("core_settings.CompanySettings", on_delete=models.CASCADE, related_name="lead_forms")
    campaign          = models.ForeignKey(Campaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="lead_forms")
    name              = models.CharField(max_length=160)
    slug              = models.SlugField(max_length=80, unique=True)
    description       = models.TextField(blank=True, default="")
    fields            = models.JSONField(default=list, blank=True)
    thank_you_message = models.CharField(max_length=300, blank=True, default="Thank you. Our team will contact you shortly.")
    redirect_url      = models.URLField(blank=True, default="")
    is_active         = models.BooleanField(default=True)
    submissions_count = models.PositiveIntegerField(default=0)
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [models.Index(fields=["company", "is_active"])]

    def __str__(self):
        return self.name


# ─── IntegrationConnection ────────────────────────────────────────────────────

class IntegrationConnection(models.Model):
    """Integration health metadata only; credentials remain in the secret store/env."""

    class Platform(models.TextChoices):
        META      = "meta",      "Meta / Facebook"
        GOOGLE    = "google",    "Google Ads"
        LINKEDIN  = "linkedin",  "LinkedIn"
        YOUTUBE   = "youtube",   "YouTube"
        WHATSAPP  = "whatsapp",  "WhatsApp"
        WEBHOOK   = "webhook",   "Webhook/API"

    company              = models.ForeignKey("core_settings.CompanySettings", on_delete=models.CASCADE, related_name="marketing_integrations")
    platform             = models.CharField(max_length=30, choices=Platform.choices)
    status               = models.CharField(max_length=20, default="disconnected", db_index=True)
    credential_reference = models.CharField(max_length=160, blank=True, default="")
    last_synced_at       = models.DateTimeField(null=True, blank=True)
    last_error           = models.TextField(blank=True, default="")
    metadata             = models.JSONField(default=dict, blank=True)
    created_at           = models.DateTimeField(auto_now_add=True)
    updated_at           = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["company", "platform"], name="unique_marketing_integration")]
        ordering    = ["platform"]

    def __str__(self):
        return f"{self.company_id}:{self.platform} ({self.status})"


# ─── Phase 6 — AI Ad Creative Engine ─────────────────────────────────────────

class AdVariant(models.Model):
    """
    AI-generated creative variant for a campaign.
    SAFETY: approved=False by default.  No auto-publish, no auto-spend.
    Admin must explicitly call the approve action to use in an ad.
    """

    class VariantType(models.TextChoices):
        AD_COPY        = "ad_copy",        "Ad Copy"
        HEADLINE       = "headline",       "Headline"
        CTA            = "cta",            "Call to Action"
        CAPTION        = "caption",        "Social Caption"
        HASHTAGS       = "hashtags",       "Hashtags"
        VIDEO_SCRIPT   = "video_script",   "Video Script"
        REEL_SCRIPT    = "reel_script",    "Reel Script"
        IMAGE_CONCEPT  = "image_concept",  "Image Concept Brief"
        VARIATION      = "variation",      "Full Ad Variation"

    class OptimizationGoal(models.TextChoices):
        CTR            = "ctr",            "Click-Through Rate"
        CPL            = "cpl",            "Cost Per Lead"
        CONVERSION     = "conversion",     "Conversion Rate"
        ENGAGEMENT     = "engagement",     "Engagement"
        REACH          = "reach",          "Reach"

    campaign        = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="ad_variants")
    created_by      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    variant_type    = models.CharField(max_length=20, choices=VariantType.choices, db_index=True)
    platform        = models.CharField(max_length=20, choices=Campaign.Channel.choices, blank=True, default="")
    optimization_goal = models.CharField(max_length=20, choices=OptimizationGoal.choices, default=OptimizationGoal.CTR)

    # AI Output
    content         = models.TextField(help_text="The AI-generated creative content")
    variant_index   = models.PositiveSmallIntegerField(default=1, help_text="1–20, variant number within a batch")

    # Performance signals (populated from CampaignMetrics after usage)
    predicted_ctr   = models.FloatField(null=True, blank=True, help_text="Model-estimated CTR")
    predicted_cpl   = models.FloatField(null=True, blank=True, help_text="Model-estimated CPL")
    ai_score        = models.FloatField(null=True, blank=True, help_text="AI quality score 0-100")

    # Approval gate — SAFETY CRITICAL
    approved        = models.BooleanField(default=False, db_index=True,
                                          help_text="Must be True before variant can be used in published ads")
    approved_by     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                        null=True, blank=True, related_name="approved_ad_variants")
    approved_at     = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")

    # AI generation metadata
    generation_metadata = models.JSONField(default=dict, blank=True,
                                           help_text="Model, prompt, tokens, generation params")
    created_at      = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-ai_score", "-created_at"]
        indexes  = [
            models.Index(fields=["campaign", "variant_type", "approved"]),
            models.Index(fields=["campaign", "platform", "approved"]),
        ]
        verbose_name        = "Ad Variant"
        verbose_name_plural = "Ad Variants"

    def approve(self, approver):
        from django.utils import timezone
        self.approved    = True
        self.approved_by = approver
        self.approved_at = timezone.now()
        self.save(update_fields=["approved", "approved_by", "approved_at", "updated_at"])

    def reject(self, reason: str = ""):
        self.approved        = False
        self.rejection_reason = reason
        self.approved_by    = None
        self.approved_at    = None
        self.save(update_fields=["approved", "rejection_reason", "approved_by", "approved_at", "updated_at"])

    def __str__(self):
        return f"[{self.get_variant_type_display()}] {self.campaign.name} — v{self.variant_index}"