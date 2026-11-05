from django.urls import path
from .views import FacebookLeadWebhookView, GoogleLeadWebhookView, LeadWebhookView

urlpatterns = [
    path("", LeadWebhookView.as_view(), name="lead-webhook"),
    path("facebook/", FacebookLeadWebhookView.as_view(), name="facebook-lead-webhook"),
    path("google/", GoogleLeadWebhookView.as_view(), name="google-lead-webhook"),
]