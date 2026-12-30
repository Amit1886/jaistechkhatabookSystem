from django.urls import path

from . import views

app_name = "rcs_messaging"

urlpatterns = [
    path("", views.hub, name="hub"),
    path("brands/draft/", views.create_brand_draft, name="create_brand_draft"),
    path("consents/save/", views.save_consent, name="save_consent"),
    path("composer/draft/", views.compose_draft, name="compose_draft"),
    path("messages/<uuid:message_id>/", views.message_detail, name="message_detail"),
    path("studio-library/", views.studio_library, name="studio_library"),
    path("governance/", views.governance_dashboard, name="governance_dashboard"),
    path("governance/versions/<uuid:version_id>/<str:action>/", views.governance_version_action, name="governance_version_action"),
    path("governance/campaigns/create/", views.governance_campaign_create, name="governance_campaign_create"),
]
