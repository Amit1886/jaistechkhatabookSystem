from django import template

register = template.Library()


@register.simple_tag
def unread_notification_count(user):
    if not user or not getattr(user, "is_authenticated", False):
        return 0
    try:
        from notifications.models import Notification
        return Notification.objects.filter(recipient=user, read_at__isnull=True).count()
    except Exception:
        return 0


@register.inclusion_tag("smart_dashboard/notification_bell.html", takes_context=True)
def notification_bell(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    unread_count = 0
    recent_notifications = []
    if user and getattr(user, "is_authenticated", False):
        try:
            from notifications.models import Notification
            unread_count = Notification.objects.filter(
                recipient=user, read_at__isnull=True
            ).count()
            recent_notifications = list(
                Notification.objects.filter(recipient=user)
                .order_by("-created_at")[:10]
            )
        except Exception:
            pass

    return {
        "request": request,
        "unread_count": unread_count,
        "recent_notifications": recent_notifications,
    }
