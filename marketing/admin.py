"""
marketing/admin.py — Phase 4+5 Enterprise Admin
=================================================
"""
import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils.html import format_html

from .models import (
    AdCreative,
    AdSet,
    Campaign,
    CampaignMessage,
    CampaignMetrics,
    CreativeAsset,
    IntegrationConnection,
    LeadForm,
    PaidAdRun,
    QRCode,
)


# ─── CSV Export Action ─────────────────────────────────────────────────────────

def _export_campaigns_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="campaigns.csv"'
    writer = csv.writer(response)
    writer.writerow([
        "ID", "Name", "Channel", "Objective", "Status",
        "Budget Daily", "Budget Total", "Budget Spent",
        "Scheduled At", "Started At", "Completed At",
        "Recipients Total", "Sent", "Failed", "Company",
    ])
    for c in queryset.select_related("company"):
        writer.writerow([
            c.id, c.name, c.channel, c.objective, c.status,
            c.budget_daily, c.budget_total, c.budget_spent,
            c.scheduled_at, c.started_at, c.completed_at,
            c.recipients_total, c.recipients_sent, c.recipients_failed,
            str(c.company),
        ])
    return response
_export_campaigns_csv.short_description = "📥 Export selected campaigns as CSV"


def _bulk_pause(modeladmin, request, queryset):
    queryset.filter(status=Campaign.Status.RUNNING).update(status=Campaign.Status.PAUSED)
_bulk_pause.short_description = "⏸ Pause selected running campaigns"


def _bulk_resume(modeladmin, request, queryset):
    queryset.filter(status=Campaign.Status.PAUSED).update(status=Campaign.Status.RUNNING)
_bulk_resume.short_description = "▶ Resume selected paused campaigns"


# ─── AdSet Inline ─────────────────────────────────────────────────────────────

class AdSetInline(admin.TabularInline):
    model          = AdSet
    extra          = 0
    show_change_link = True
    fields         = ("name", "status", "budget_daily", "start_date", "end_date", "optimization_goal")
    readonly_fields = ()


# ─── CampaignMetrics Inline ───────────────────────────────────────────────────

class CampaignMetricsInline(admin.TabularInline):
    model           = CampaignMetrics
    extra           = 0
    show_change_link = True
    readonly_fields = (
        "date", "platform_account",
        "impressions", "reach", "clicks", "spend",
        "leads", "qualified_leads", "customers", "revenue",
        "ctr", "cpc", "cpl", "roas", "conversion_rate",
        "synced_at",
    )
    fields = readonly_fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# ─── Campaign Admin ────────────────────────────────────────────────────────────

@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display   = (
        "id", "name", "channel_badge", "objective", "status_badge", "company",
        "budget_daily", "budget_spent_display", "budget_total",
        "recipients_total", "recipients_sent",
        "scheduled_at", "started_at", "created_at",
    )
    list_filter    = ("channel", "status", "objective", "company")
    search_fields  = ("name", "company__name")
    raw_id_fields  = ("company", "created_by")
    inlines        = [AdSetInline, CampaignMetricsInline]
    actions        = [_export_campaigns_csv, _bulk_pause, _bulk_resume]
    list_per_page  = 30
    date_hierarchy = "created_at"
    readonly_fields = (
        "recipients_total", "recipients_sent", "recipients_failed",
        "started_at", "completed_at", "last_error",
        "created_at", "updated_at",
    )
    fieldsets = (
        ("Campaign Identity", {
            "fields": ("company", "created_by", "name", "channel", "objective", "status"),
        }),
        ("Audience & Targeting", {
            "fields": ("audience", "pincodes", "language"),
            "classes": ("collapse",),
        }),
        ("Budget", {
            "fields": ("budget_daily", "budget_total", "budget_spent", "optimize_goal"),
        }),
        ("Creative / AI", {
            "fields": ("ai_prompt", "ad_copy", "ai_creative_url"),
            "classes": ("collapse",),
        }),
        ("Schedule", {
            "fields": ("scheduled_at", "started_at", "completed_at"),
        }),
        ("Delivery Stats", {
            "fields": ("recipients_total", "recipients_sent", "recipients_failed", "last_error"),
            "classes": ("collapse",),
        }),
        ("Metadata", {
            "fields": ("metadata", "created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    @admin.display(description="Channel")
    def channel_badge(self, obj):
        colors = {
            "facebook": "#1877f2", "instagram": "#e1306c", "google": "#4285f4",
            "youtube": "#ff0000", "linkedin": "#0077b5", "whatsapp": "#25d366",
            "sms": "#6c757d", "email": "#fd7e14", "ott": "#6f42c1", "other": "#495057",
        }
        color = colors.get(obj.channel, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:12px;font-size:11px">{}</span>',
            color, obj.get_channel_display(),
        )

    @admin.display(description="Spent")
    def budget_spent_display(self, obj):
        if obj.budget_total and obj.budget_spent:
            pct = min(int(obj.budget_spent / obj.budget_total * 100), 100)
            color = "#dc3545" if pct > 90 else "#fd7e14" if pct > 70 else "#28a745"
            return format_html(
                '₹{} <span style="color:{};font-size:10px">({}%)</span>',
                obj.budget_spent, color, pct,
            )
        return f"₹{obj.budget_spent}"

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            "draft": "#6c757d", "scheduled": "#0d6efd", "running": "#28a745",
            "paused": "#fd7e14", "completed": "#17a2b8", "failed": "#dc3545", "cancelled": "#343a40",
        }
        color = colors.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:12px;font-size:11px">{}</span>',
            color, obj.get_status_display(),
        )


# ─── CampaignMetrics Admin ─────────────────────────────────────────────────────

@admin.register(CampaignMetrics)
class CampaignMetricsAdmin(admin.ModelAdmin):
    list_display  = (
        "campaign", "date", "platform_account",
        "impressions", "reach", "clicks",
        "spend", "leads", "customers", "revenue",
        "ctr", "cpc", "cpl", "roas", "conversion_rate",
    )
    list_filter   = ("date", "campaign__channel", "campaign__company")
    search_fields = ("campaign__name", "platform_account")
    raw_id_fields = ("campaign",)
    date_hierarchy = "date"
    readonly_fields = (
        "synced_at", "ctr", "cpc", "cpl", "cpa", "roas", "conversion_rate",
    )
    list_per_page = 50


# ─── AdCreative Inline ────────────────────────────────────────────────────────

class AdCreativeInline(admin.TabularInline):
    model           = AdCreative
    extra           = 0
    show_change_link = True
    fields          = ("name", "headline", "cta", "status", "landing_page")


# ─── AdSet Admin ──────────────────────────────────────────────────────────────

@admin.register(AdSet)
class AdSetAdmin(admin.ModelAdmin):
    list_display  = (
        "id", "name", "campaign", "status",
        "age_min", "age_max", "budget_daily", "budget_total",
        "start_date", "end_date", "optimization_goal",
    )
    list_filter   = ("status", "optimization_goal", "campaign__channel")
    search_fields = ("name", "campaign__name")
    raw_id_fields = ("campaign",)
    inlines       = [AdCreativeInline]


# ─── AdCreative Admin ─────────────────────────────────────────────────────────

@admin.register(AdCreative)
class AdCreativeAdmin(admin.ModelAdmin):
    list_display  = ("id", "headline", "ad_set", "cta", "status", "created_at")
    list_filter   = ("status", "cta", "ad_set__campaign__channel")
    search_fields = ("headline", "primary_text", "ad_set__name")
    raw_id_fields = ("ad_set", "creative_asset", "lead_form")


# ─── CampaignMessage Admin ────────────────────────────────────────────────────

@admin.register(CampaignMessage)
class CampaignMessageAdmin(admin.ModelAdmin):
    list_display  = ("id", "campaign", "destination", "status", "created_at", "sent_at")
    list_filter   = ("status",)
    search_fields = ("destination", "campaign__name")
    raw_id_fields = ("campaign", "lead", "user")


# ─── QRCode Admin ─────────────────────────────────────────────────────────────

@admin.register(QRCode)
class QRCodeAdmin(admin.ModelAdmin):
    list_display  = ("id", "kind", "agent", "campaign", "scan_count", "created_at")
    list_filter   = ("kind",)
    search_fields = ("target_url",)


# ─── LeadForm Admin ───────────────────────────────────────────────────────────

@admin.register(LeadForm)
class LeadFormAdmin(admin.ModelAdmin):
    list_display     = ("name", "company", "campaign", "is_active", "submissions_count", "created_at")
    list_filter      = ("is_active", "company")
    search_fields    = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields  = ("submissions_count", "created_at", "updated_at")


# ─── IntegrationConnection Admin ──────────────────────────────────────────────

@admin.register(IntegrationConnection)
class IntegrationConnectionAdmin(admin.ModelAdmin):
    list_display  = ("company", "platform", "status_badge", "last_synced_at", "updated_at")
    list_filter   = ("platform", "status")
    search_fields = ("company__name",)
    readonly_fields = ("last_synced_at", "last_error", "created_at", "updated_at")

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {"connected": "#28a745", "configured": "#fd7e14", "disconnected": "#dc3545", "error": "#dc3545"}
        color  = colors.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:12px;font-size:11px">{}</span>',
            color, obj.status.title(),
        )


# ─── PaidAdRun Admin ──────────────────────────────────────────────────────────

@admin.register(PaidAdRun)
class PaidAdRunAdmin(admin.ModelAdmin):
    list_display  = ("id", "campaign", "vendor", "channel", "status", "budget_spent", "impressions", "clicks", "conversions", "queued_at")
    list_filter   = ("status", "channel")
    search_fields = ("campaign__name", "vendor__name")
    raw_id_fields = ("campaign", "vendor")


# ─── CreativeAsset Admin ──────────────────────────────────────────────────────

@admin.register(CreativeAsset)
class CreativeAssetAdmin(admin.ModelAdmin):
    list_display  = ("id", "vendor", "kind", "title", "created_at")
    list_filter   = ("kind",)
    search_fields = ("title", "vendor__name")
    raw_id_fields = ("vendor", "product")