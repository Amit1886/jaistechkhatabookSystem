from django.contrib import admin

from crm.models import (
    CallLog,
    CustomerNote,
    CustomerProfile,
    CRMInteraction,
    Deal,
    FollowUp,
    LeadConversion,
    LocalShop,
    Pipeline,
    PipelineStage,
)


@admin.register(Pipeline)
class PipelineAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_default", "is_active", "created_at")
    list_filter = ("is_default", "is_active")


@admin.register(PipelineStage)
class PipelineStageAdmin(admin.ModelAdmin):
    list_display = ("id", "pipeline", "name", "color", "probability", "sort_order", "is_active")
    list_filter = ("pipeline", "is_active")
    ordering = ("pipeline", "sort_order")


@admin.register(Deal)
class DealAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "customer", "pipeline", "stage", "value", "expected_close_date", "is_won", "is_lost", "created_at")
    list_filter = ("pipeline", "stage", "is_won", "is_lost", "expected_close_date")
    search_fields = ("title", "customer__user__first_name", "customer__user__last_name", "customer__user__username")


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "company", "lifecycle_stage", "last_contacted_at")


@admin.register(CustomerNote)
class CustomerNoteAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "author", "created_at")


@admin.register(CallLog)
class CallLogAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "agent", "direction", "duration_seconds", "created_at")


@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "owner", "title", "due_at", "completed_at")


@admin.register(LocalShop)
class LocalShopAdmin(admin.ModelAdmin):
    list_display = ("id", "shop_name", "mobile", "agent", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("shop_name", "mobile")

@admin.register(CRMInteraction)
class CRMInteractionAdmin(admin.ModelAdmin):
    list_display = ("customer", "channel", "subject", "owner", "scheduled_at", "status", "created_at")
    list_filter = ("channel", "status")
    search_fields = ("subject", "body", "customer__user__username")


@admin.register(LeadConversion)
class LeadConversionAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "lead", "deal", "campaign", "revenue", "converted_at")
    list_filter = ("campaign", "converted_at")
    search_fields = ("customer__user__username", "lead__name")
    date_hierarchy = "converted_at"