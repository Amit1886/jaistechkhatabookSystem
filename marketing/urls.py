from django.urls import path
from marketing.views import CampaignBuilderView, IntegrationHubView, LeadFormsView, MarketingCommandCenterView, PublicLeadFormView

app_name = "marketing"
urlpatterns = [
    path("", MarketingCommandCenterView.as_view(), name="command_center"),
    path("campaigns/new/", CampaignBuilderView.as_view(), name="campaign_builder"),
    path("lead-forms/", LeadFormsView.as_view(), name="lead_forms"),
    path("integrations/", IntegrationHubView.as_view(), name="integrations"),
    path("forms/<slug:slug>/", PublicLeadFormView.as_view(), name="public_lead_form"),
]