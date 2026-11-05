from django.urls import include, path
from rest_framework.routers import DefaultRouter

from notifications.views import (
    DeliveryLogViewSet,
    NotificationViewSet,
    NotificationTemplateViewSet,
)

router = DefaultRouter()
router.register("notifications", NotificationViewSet, basename="notifications")
router.register("notification-templates", NotificationTemplateViewSet, basename="notification-template")
router.register("delivery-logs", DeliveryLogViewSet, basename="delivery-log")

urlpatterns = [path("", include(router.urls))]