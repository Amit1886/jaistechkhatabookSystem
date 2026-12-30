from django.urls import include, path
from rest_framework.routers import DefaultRouter

from api_integrations import views

app_name = "api_integrations"

router = DefaultRouter()
router.register("connections", views.IntegrationConnectionViewSet, basename="integration-connections")

urlpatterns = [
    path("marketplace/", views.marketplace_catalog_view, name="marketplace_catalog"),
    path("marketplace/connected/", views.customer_connected_apps_view, name="customer_connected_apps"),
    path("marketplace/toggle/<str:app_id>/", views.customer_toggle_app_view, name="customer_toggle_app"),
    path("marketplace/admin/", views.admin_marketplace_manage_view, name="admin_marketplace_manage"),
    path("api/", include(router.urls)),
]

