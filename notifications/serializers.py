from rest_framework import serializers

from notifications.models import DeliveryLog, Notification, NotificationTemplate


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "company",
            "recipient",
            "branch",
            "title",
            "message",
            "type",
            "priority",
            "status",
            "source",
            "entity_type",
            "entity_id",
            "action_url",
            "dedupe_key",
            "scheduled_at",
            "read_at",
            "created_at",
        ]
        read_only_fields = [
            "company",
            "recipient",
            "branch",
            "status",
            "created_at",
            "read_at",
        ]


class DeliveryLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryLog
        fields = [
            "id",
            "notification",
            "channel",
            "status",
            "provider",
            "provider_message_id",
            "error",
            "attempts",
            "sent_at",
            "created_at",
        ]
        read_only_fields = ["notification", "created_at"]


class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = [
            "id",
            "code",
            "name",
            "type",
            "priority",
            "title_template",
            "body_template",
            "action_url_template",
            "is_active",
        ]
        read_only_fields = ["created_at", "updated_at"]