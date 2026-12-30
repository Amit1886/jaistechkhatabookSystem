from django.urls import path
from .views import (
    PublicCardDetailView,
    PublicCardVCardDownloadView,
    PublicCardTrackInteractionAPI,
    CardPrintBadgeView,
    PublicCardPayInitiateAPI,
    PublicCardPayVerifyAPI,
    PublicCardPaymentWebhookAPI,
    PublicCardBuyNowAPI,
    CardAIAssistantAPI,
)

app_name = "public_card"

urlpatterns = [
    path("<slug:slug>/", PublicCardDetailView.as_view(), name="card_detail"),
    path("<slug:slug>/vcard/", PublicCardVCardDownloadView.as_view(), name="card_vcard"),
    path("<slug:slug>/print/", CardPrintBadgeView.as_view(), name="card_print"),
    path("<slug:slug>/track/", PublicCardTrackInteractionAPI.as_view(), name="card_track"),
    path("<slug:slug>/pay/initiate/", PublicCardPayInitiateAPI.as_view(), name="card_pay_initiate"),
    path("<slug:slug>/pay/verify/", PublicCardPayVerifyAPI.as_view(), name="card_pay_verify"),
    path("<slug:slug>/pay/webhook/", PublicCardPaymentWebhookAPI.as_view(), name="card_pay_webhook"),
    path("<slug:slug>/buy-now/", PublicCardBuyNowAPI.as_view(), name="card_buy_now"),
    path("<slug:slug>/ai-assistant/", CardAIAssistantAPI.as_view(), name="card_ai_assistant"),
]
