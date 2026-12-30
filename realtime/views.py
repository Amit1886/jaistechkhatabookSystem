from django.http import JsonResponse
from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from .models import RealtimeEvent
from .serializers import RealtimeEventSerializer
from realtime.services.scope_resolver import resolve_user_event_groups


class RealtimeEventViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Tenant-scoped Read-Only Event Viewset.
    Superusers can view all; ordinary users view events on their authorized channels.
    """
    serializer_class = RealtimeEventSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if getattr(user, "is_superuser", False):
            return RealtimeEvent.objects.all().order_by("-id")

        scope_info = resolve_user_event_groups(user)
        channels = [f"tenant_{user.id}"]
        if scope_info.get("company_id"):
            channels.append(f"tenant_company_{scope_info['company_id']}")
        if scope_info.get("tenant_id"):
            channels.append(f"tenant_{scope_info['tenant_id']}")

        return RealtimeEvent.objects.filter(channel__in=channels).order_by("-id")


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def realtime_health_view(request):
    """
    Health check and live fallback polling endpoint with cursor pagination for authenticated ERP clients.
    Supports:
    - ?poll=1 (polling mode flag)
    - ?after_id=<int> (fetch only events newer than given cursor)
    - ?limit=<int> (max events, default 20, max 100)
    """
    user = request.user
    scope_info = resolve_user_event_groups(user)
    
    channels = [f"tenant_{user.id}"]
    if scope_info.get("company_id"):
        channels.append(f"tenant_company_{scope_info['company_id']}")
    if scope_info.get("tenant_id"):
        channels.append(f"tenant_{scope_info['tenant_id']}")

    base_qs = RealtimeEvent.objects.filter(channel__in=channels)
    recent_events_count = base_qs.count()

    is_poll = bool(request.GET.get("poll"))
    after_id_raw = request.GET.get("after_id")
    limit_raw = request.GET.get("limit", "20")

    try:
        limit = min(int(limit_raw), 100)
    except Exception:
        limit = 20

    events_data = []
    latest_cursor = None

    if is_poll:
        poll_qs = base_qs
        if after_id_raw and after_id_raw.isdigit():
            poll_qs = poll_qs.filter(id__gt=int(after_id_raw))

        # Order ascending by ID to process chronologically
        events = list(poll_qs.order_by("id")[:limit])
        for ev in events:
            payload = ev.payload if isinstance(ev.payload, dict) else {}
            events_data.append({
                "id": ev.id,
                "channel": ev.channel,
                "event_type": ev.event_type,
                "payload": payload,
                "created_at": ev.created_at.isoformat() if hasattr(ev, "created_at") and ev.created_at else None,
            })
            latest_cursor = ev.id

    return JsonResponse({
        "status": "healthy",
        "tenant_id": scope_info.get("tenant_id") or user.id,
        "company_id": scope_info.get("company_id"),
        "user_id": user.id,
        "is_authenticated": True,
        "recent_events_count": recent_events_count,
        "fallback_mode": is_poll,
        "events": events_data,
        "latest_cursor": latest_cursor,
        "cursor_has_more": len(events_data) == limit,
    })
