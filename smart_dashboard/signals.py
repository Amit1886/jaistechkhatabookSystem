from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender="notifications.Notification")
def on_notification_created(sender, instance, created, **kwargs):
    if not created:
        return
    from smart_dashboard.models import NotificationAudit

    NotificationAudit.objects.create(
        notification=instance,
        action="created",
        channel="in_app",
    )
