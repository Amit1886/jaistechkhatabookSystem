from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import RealtimeEventViewSet, realtime_health_view

router = DefaultRouter()
router.register("events", RealtimeEventViewSet, basename="realtime-event")

urlpatterns = [
    path("health/", realtime_health_view, name="realtime-health"),
    path("", include(router.urls)),
]
