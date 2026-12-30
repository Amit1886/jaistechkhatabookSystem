from django.urls import include, path
from rest_framework.routers import DefaultRouter

from marketing.views import (
    AdCreativeViewSet,
    AdSetViewSet,
    AdVariantViewSet,
    CampaignMessageViewSet,
    CampaignMetricsViewSet,
    CampaignViewSet,
    IntegrationConnectionViewSet,
)

router = DefaultRouter()
router.register("campaigns",           CampaignViewSet,              basename="marketing-campaigns")
router.register("campaign-messages",   CampaignMessageViewSet,       basename="marketing-campaign-messages")
router.register("campaign-metrics",    CampaignMetricsViewSet,       basename="marketing-campaign-metrics")
router.register("ad-sets",             AdSetViewSet,                 basename="marketing-ad-sets")
router.register("ad-creatives",        AdCreativeViewSet,            basename="marketing-ad-creatives")
router.register("ad-variants",         AdVariantViewSet,             basename="marketing-ad-variants")
router.register("integrations",        IntegrationConnectionViewSet,  basename="marketing-integrations")

urlpatterns = [path("", include(router.urls))]