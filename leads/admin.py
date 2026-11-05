"""
leads/admin.py — Enterprise Lead Admin
"""
from __future__ import annotations

import csv
from django.contrib import admin, messages
from django.http import HttpResponse
from django.utils import timezone

from .models import Lead, LeadActivity, LeadDuplicateRule


# ---------------------------------------------------------------------------
# Inline: LeadActivity
# ---------------------------------------------------------------------------
class LeadActivityInline(admin.TabularInline):
    model = LeadActivity
    extra = 0
    readonly_fields = ("activity_type", "actor", "note", "payload", "created_at")
    fields = ("activity_type", "actor", "note", "created_at")
    ordering = ("-created_at",)
    max_num = 20
    can_delete = False


# ---------------------------------------------------------------------------
# Bulk actions
# ---------------------------------------------------------------------------
def _export_leads_csv(modeladmin, request, queryset):
    """Export selected leads as CSV."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="leads_{timezone.now().strftime("%Y%m%d_%H%M%S")}.csv"'
    writer = csv.writer(response)
    writer.writerow([
        "ID", "Name", "Mobile", "WhatsApp", "Email", "Company",
        "City", "State", "Country", "Pincode",
        "Source", "Source Platform", "Status", "Stage",
        "Lead Stage", "Priority", "Score", "Assigned To", "Assigned Team",
        "Campaign", "UTM Source", "UTM Medium", "UTM Campaign",
        "Ad Set", "Ad", "Keyword",
        "Interaction Count", "Conversion Status",
        "Consent", "Created At", "Last Contacted",
    ])
    for lead in queryset.select_related("company", "campaign", "assigned_to"):
        writer.writerow([
            lead.pk, lead.name, lead.mobile, lead.whatsapp_number, lead.email,
            lead.company_name, lead.city, lead.state, lead.country, lead.pincode_text,
            lead.source, lead.source_platform, lead.status, lead.lead_stage,
            lead.get_lead_stage_display(), lead.priority, lead.score,
            lead.assigned_to.username if lead.assigned_to else "",
            lead.assigned_team,
            lead.campaign.name if lead.campaign else "",
            lead.utm_source, lead.utm_medium, lead.utm_campaign,
            lead.ad_set, lead.ad, lead.keyword,
            lead.interaction_count, lead.conversion_status,
            lead.consent,
            lead.created_at.strftime("%Y-%m-%d %H:%M") if lead.created_at else "",
            lead.last_contacted_at.strftime("%Y-%m-%d %H:%M") if lead.last_contacted_at else "",
        ])
    return response

_export_leads_csv.short_description = "Export selected leads to CSV"


def _mark_hot(modeladmin, request, queryset):
    updated = queryset.update(status=Lead.Status.HOT)
    messages.success(request, f"{updated} leads marked as Hot.")

_mark_hot.short_description = "Mark selected as Hot"


def _mark_qualified(modeladmin, request, queryset):
    updated = queryset.update(status=Lead.Status.QUALIFIED)
    messages.success(request, f"{updated} leads marked as Qualified.")

_mark_qualified.short_description = "Mark selected as Qualified"


def _mark_lost(modeladmin, request, queryset):
    updated = queryset.update(status=Lead.Status.LOST)
    messages.success(request, f"{updated} leads marked as Lost.")

_mark_lost.short_description = "Mark selected as Lost"


# ---------------------------------------------------------------------------
# LeadAdmin
# ---------------------------------------------------------------------------
@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = (
        "id", "name", "mobile", "whatsapp_number", "email",
        "source", "status", "lead_stage", "score", "priority",
        "assigned_to", "assigned_team", "company",
        "interaction_count", "conversion_status", "created_at",
    )
    list_display_links = ("id", "name")
    list_filter = (
        "source", "status", "lead_stage", "priority",
        "conversion_status", "consent", "company",
        ("created_at", admin.DateFieldListFilter),
    )
    search_fields = (
        "name", "mobile", "whatsapp_number", "email",
        "company_name", "external_id", "assigned_team",
    )
    readonly_fields = (
        "created_at", "updated_at", "last_contacted_at",
        "first_touch", "last_touch", "interaction_count",
    )
    raw_id_fields = ("assigned_to", "company", "campaign", "crm_customer", "pincode")
    inlines = [LeadActivityInline]
    actions = [_export_leads_csv, _mark_hot, _mark_qualified, _mark_lost]
    list_per_page = 50
    date_hierarchy = "created_at"

    fieldsets = (
        ("Contact Info", {
            "fields": (
                "name", "mobile", "whatsapp_number", "email",
                "company_name", "city", "state", "country", "pincode_text", "pincode",
            ),
        }),
        ("Lead Classification", {
            "fields": (
                "company", "source", "source_platform", "status", "lead_stage",
                "conversion_status", "score", "priority", "assigned_to", "assigned_team",
            ),
        }),
        ("Campaign & CRM", {
            "fields": ("campaign", "crm_customer"),
        }),
        ("Attribution / Tracking", {
            "classes": ("collapse",),
            "fields": (
                "ad_set", "ad", "keyword", "landing_page",
                "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
                "external_id",
            ),
        }),
        ("Preferences", {
            "classes": ("collapse",),
            "fields": ("tags", "consent", "communication_preferences"),
        }),
        ("Timestamps & Meta", {
            "classes": ("collapse",),
            "fields": (
                "first_touch", "last_touch", "interaction_count",
                "next_followup_at", "last_contacted_at",
                "created_at", "updated_at", "metadata",
            ),
        }),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        company = getattr(getattr(request.user, "userprofile", None), "company", None)
        return qs.filter(company=company)


# ---------------------------------------------------------------------------
# LeadActivityAdmin
# ---------------------------------------------------------------------------
@admin.register(LeadActivity)
class LeadActivityAdmin(admin.ModelAdmin):
    list_display = ("id", "lead", "activity_type", "actor", "note_short", "created_at")
    list_filter = ("activity_type",)
    search_fields = ("lead__name", "lead__mobile", "note")
    readonly_fields = ("created_at",)

    def note_short(self, obj):
        return (obj.note or "")[:80]
    note_short.short_description = "Note"


# ---------------------------------------------------------------------------
# LeadDuplicateRuleAdmin
# ---------------------------------------------------------------------------
@admin.register(LeadDuplicateRule)
class LeadDuplicateRuleAdmin(admin.ModelAdmin):
    list_display = (
        "company", "is_active",
        "check_mobile", "check_email", "check_whatsapp", "check_external_id",
        "check_crm_customer", "check_open_lead_only", "dedup_window_days",
        "auto_merge", "notify_on_merge",
    )
    list_filter = ("is_active", "check_open_lead_only", "auto_merge")
    search_fields = ("company__name",)
    raw_id_fields = ("company",)

    fieldsets = (
        ("Company", {"fields": ("company", "is_active")}),
        ("What To Check", {
            "description": "Select which fields to use for duplicate detection.",
            "fields": (
                "check_mobile", "check_email", "check_whatsapp",
                "check_external_id", "check_crm_customer",
            ),
        }),
        ("Scope", {
            "fields": ("check_open_lead_only", "dedup_window_days"),
        }),
        ("Action on Duplicate", {
            "fields": ("auto_merge", "notify_on_merge"),
        }),
    )
