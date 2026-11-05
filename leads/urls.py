from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    LeadActivityViewSet,
    LeadDuplicateRuleViewSet,
    LeadViewSet,
    WebhookIngestView,
)

router = DefaultRouter()
router.register("leads",            LeadViewSet,              basename="leads")
router.register("lead-activities",  LeadActivityViewSet,      basename="lead-activities")
router.register("dedup-rules",      LeadDuplicateRuleViewSet, basename="dedup-rules")

urlpatterns = [
    path("", include(router.urls)),
    # Public webhook endpoint — receives raw payloads from ad platforms / forms
    # POST /api/leads/webhook/facebook/
    # POST /api/leads/webhook/google/
    # POST /api/leads/webhook/whatsapp/
    # POST /api/leads/webhook/form/
    # ... any source slug is accepted
    path("webhook/<str:source>/", WebhookIngestView.as_view(), name="leads-webhook-ingest"),
]
