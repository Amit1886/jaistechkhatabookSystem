from django.contrib import admin

from smart_dashboard.models import (
    NotificationTemplate,
    UserNotificationPreference,
    DeliveryLog,
    NotificationAudit,
    Holiday,
    CalendarEvent,
    SmartDashboardWidget,
    Festival,
)


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "template_type", "channel", "is_active", "created_at")
    list_filter = ("template_type", "channel", "is_active")
    search_fields = ("name", "subject", "body_template")


@admin.register(UserNotificationPreference)
class UserNotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "email_notifications", "sms_notifications", "whatsapp_notifications", "browser_notifications", "in_app_notifications", "rcs_notifications")
    search_fields = ("user__username", "user__email")


@admin.register(DeliveryLog)
class DeliveryLogAdmin(admin.ModelAdmin):
    list_display = ("notification", "channel", "status", "provider", "sent_at", "created_at")
    list_filter = ("channel", "status")
    search_fields = ("notification__title", "external_id")
    readonly_fields = ("created_at",)


@admin.register(NotificationAudit)
class NotificationAuditAdmin(admin.ModelAdmin):
    list_display = ("notification", "action", "channel", "actor", "timestamp")
    list_filter = ("action", "channel")
    search_fields = ("notification__title", "detail")
    readonly_fields = ("timestamp",)


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("name", "date", "holiday_type", "is_national", "is_active", "company", "branch")
    list_filter = ("holiday_type", "is_national", "is_active")
    search_fields = ("name",)


@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "start_datetime", "end_datetime", "is_reminder")
    list_filter = ("is_reminder", "is_all_day")
    search_fields = ("title", "description")
    date_hierarchy = "start_datetime"


@admin.register(SmartDashboardWidget)
class SmartDashboardWidgetAdmin(admin.ModelAdmin):
    list_display = ("user", "widget_type", "is_enabled", "position")
    list_filter = ("widget_type", "is_enabled")
    search_fields = ("user__username",)


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ("name", "date", "festival_type", "icon_category", "is_active", "company")
    list_filter = ("festival_type", "icon_category", "is_active")
    search_fields = ("name", "description")
    date_hierarchy = "date"
