from django.contrib import admin

from notifications.models import DeliveryLog, Notification, NotificationTemplate


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "recipient",
        "title",
        "type",
        "priority",
        "status",
        "read_at",
        "created_at",
    )
    list_filter = ("type", "priority", "status", "source")
    search_fields = ("title", "message", "source", "entity_id")
    date_hierarchy = "created_at"


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ("id", "code", "name", "type", "priority", "is_active")
    list_filter = ("type", "priority", "is_active")
    search_fields = ("code", "name")


@admin.register(DeliveryLog)
class DeliveryLogAdmin(admin.ModelAdmin):
    list_display = ("id", "notification", "channel", "status", "provider", "sent_at")
    list_filter = ("channel", "status")
    search_fields = ("provider", "provider_message_id", "error")
    date_hierarchy = "created_at"