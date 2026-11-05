from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from notifications.models import DeliveryLog, Notification, NotificationTemplate
from notifications.serializers import (
    DeliveryLogSerializer,
    NotificationSerializer,
    NotificationTemplateSerializer,
)
from django.utils import timezone


class NotificationViewSet(viewsets.ModelViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if user.is_superuser:
            return qs
        return qs.filter(recipient=user)

    def perform_create(self, serializer):
        user = self.request.user
        company = getattr(getattr(user, "userprofile", None), "company", None)
        serializer.save(recipient=user, company=company)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        from notifications.services import notification_service

        updated = notification_service.mark_all_read(request.user)
        return Response({"status": "ok", "updated": updated})

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        from notifications.services import notification_service

        notification = notification_service.mark_read(self.get_object())
        return Response(
            NotificationSerializer(notification, context={"request": request}).data
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        from notifications.services import notification_service

        reason = request.data.get("reason", "")
        notification = notification_service.cancel(self.get_object(), reason=reason)
        return Response(
            NotificationSerializer(notification, context={"request": request}).data
        )


class NotificationTemplateViewSet(viewsets.ModelViewSet):
    queryset = NotificationTemplate.objects.all()
    serializer_class = NotificationTemplateSerializer
    permission_classes = [permissions.IsAdminUser]


class DeliveryLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DeliveryLog.objects.all()
    serializer_class = DeliveryLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if user.is_superuser:
            return qs
        return qs.filter(notification__recipient=user)