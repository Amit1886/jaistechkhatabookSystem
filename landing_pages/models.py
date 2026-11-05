"""
landing_pages/models.py — Phase 9: Landing Page Builder
=========================================================
Models:
  LandingPage            — page with UTM tracking, sections config
  LandingPageSection     — individual draggable section
  LandingPageSubmission  — lead captured from landing page with full UTM
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils.text import slugify


class LandingPage(models.Model):
    """A published landing page with UTM tracking and drag-drop sections."""

    company    = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        related_name="landing_pages",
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
        related_name="landing_pages",
    )

    # Identity
    title        = models.CharField(max_length=200)
    slug         = models.SlugField(max_length=200, unique=True, blank=True,
                                    help_text="Auto-generated from title if blank")
    page_key     = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    # SEO
    meta_title       = models.CharField(max_length=120, blank=True, default="")
    meta_description = models.CharField(max_length=320, blank=True, default="")
    meta_keywords    = models.CharField(max_length=300, blank=True, default="")
    og_image         = models.ImageField(upload_to="landing_pages/og/", null=True, blank=True)

    # Publishing
    is_published  = models.BooleanField(default=False, db_index=True)
    published_at  = models.DateTimeField(null=True, blank=True)
    password      = models.CharField(max_length=100, blank=True, default="",
                                     help_text="Optional page password")

    # UTM tracking — always ON for landing pages
    utm_tracking_enabled = models.BooleanField(default=True)

    # Style
    brand_color      = models.CharField(max_length=7, default="#2563EB")
    background_color = models.CharField(max_length=7, default="#FFFFFF")
    font_family      = models.CharField(max_length=100, default="Inter, sans-serif")
    custom_css       = models.TextField(blank=True, default="")
    favicon          = models.ImageField(upload_to="landing_pages/favicons/", null=True, blank=True)

    # Analytics
    views_count      = models.PositiveIntegerField(default=0)
    submissions_count = models.PositiveIntegerField(default=0)

    # Webhook / external integrations
    webhook_url      = models.URLField(blank=True, default="")
    redirect_after_submit = models.URLField(blank=True, default="")

    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering     = ["-created_at"]
        verbose_name = "Landing Page"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180]
            slug = base
            n = 1
            while LandingPage.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    @property
    def public_url(self):
        return f"/lp/{self.slug}/"


class LandingPageSection(models.Model):
    """One draggable section on a landing page."""

    class SectionType(models.TextChoices):
        HERO         = "hero",         "Hero Section"
        PRODUCT      = "product",      "Product / Service"
        BENEFITS     = "benefits",     "Benefits / Features"
        PRICING      = "pricing",      "Pricing"
        TESTIMONIALS = "testimonials", "Testimonials"
        FAQ          = "faq",          "FAQ"
        LEAD_FORM    = "lead_form",    "Lead Form"
        CTA          = "cta",          "Call to Action"
        WHATSAPP     = "whatsapp",     "WhatsApp Button"
        CALL_BUTTON  = "call_button",  "Call Button"
        COUNTDOWN    = "countdown",    "Countdown Timer"
        VIDEO        = "video",        "Video"
        GALLERY      = "gallery",      "Image Gallery"
        TRUST_BADGES = "trust_badges", "Trust Badges / Logos"
        STATS        = "stats",        "Stats / Numbers"
        TEAM         = "team",         "Team"
        BLANK        = "blank",        "Blank / Custom HTML"

    page         = models.ForeignKey(LandingPage, on_delete=models.CASCADE, related_name="sections")
    section_type = models.CharField(max_length=20, choices=SectionType.choices)
    order        = models.PositiveSmallIntegerField(default=0)
    is_visible   = models.BooleanField(default=True)

    # Config blob — flexible JSON for any section type
    config       = models.JSONField(default=dict, blank=True,
                                    help_text="Section content: headline, body, images, CTA text, etc.")

    # Lead form linkage
    lead_form    = models.ForeignKey(
        "lead_forms.LeadForm",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="landing_page_sections",
        help_text="For LEAD_FORM section type",
    )

    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.page.title} → {self.get_section_type_display()} (order {self.order})"


class LandingPageSubmission(models.Model):
    """Lead captured from a landing page — stores full UTM attribution."""

    page = models.ForeignKey(LandingPage, on_delete=models.CASCADE, related_name="submissions")
    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="landing_page_submissions",
    )
    lead_form_submission = models.ForeignKey(
        "lead_forms.LeadFormSubmission",
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    # Full UTM attribution (Phase 9 requirement)
    utm_source   = models.CharField(max_length=160, blank=True, default="")
    utm_medium   = models.CharField(max_length=160, blank=True, default="")
    utm_campaign = models.CharField(max_length=160, blank=True, default="")
    utm_content  = models.CharField(max_length=160, blank=True, default="")
    utm_term     = models.CharField(max_length=160, blank=True, default="")
    referrer     = models.URLField(blank=True, default="")
    gclid        = models.CharField(max_length=200, blank=True, default="", help_text="Google click ID")
    fbclid       = models.CharField(max_length=200, blank=True, default="", help_text="Facebook click ID")

    # Request
    ip_address   = models.GenericIPAddressField(null=True, blank=True)
    user_agent   = models.TextField(blank=True, default="")
    is_duplicate = models.BooleanField(default=False)

    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering     = ["-submitted_at"]
        verbose_name = "Landing Page Submission"

    def __str__(self):
        return f"LP Submission #{self.pk} — {self.page.title}"


class LandingPageView(models.Model):
    """Analytics — one row per page view (not per unique visitor)."""

    page         = models.ForeignKey(LandingPage, on_delete=models.CASCADE, related_name="page_views")
    utm_source   = models.CharField(max_length=160, blank=True, default="")
    utm_medium   = models.CharField(max_length=160, blank=True, default="")
    utm_campaign = models.CharField(max_length=160, blank=True, default="")
    ip_address   = models.GenericIPAddressField(null=True, blank=True)
    user_agent   = models.TextField(blank=True, default="")
    viewed_at    = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-viewed_at"]

    def __str__(self):
        return f"View of {self.page.title} at {self.viewed_at}"
