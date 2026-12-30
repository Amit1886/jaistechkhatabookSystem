from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DailyCashSummaryViewSet,
    PaymentTransactionViewSet,
    razorpay_webhook,
    tenant_gateway_webhook,
    api_available_payment_gateways,
    api_initiate_checkout,
    api_transaction_status,
)

router = DefaultRouter()
router.register("transactions", PaymentTransactionViewSet, basename="payment-transaction")
router.register("daily-cash", DailyCashSummaryViewSet, basename="payment-daily-cash")

urlpatterns = [
    # Universal Multi-Tenant APIs (Phase 4)
    path("gateways/available/", api_available_payment_gateways, name="api-gateways-available"),
    path("checkout/", api_initiate_checkout, name="api-initiate-checkout"),
    path("transactions/<int:transaction_id>/status/", api_transaction_status, name="api-transaction-status"),

    # Multi-tenant secure webhook router
    path("gateway/webhook/<str:webhook_token>/", tenant_gateway_webhook, name="tenant-gateway-webhook"),
    # Legacy Razorpay vendor endpoint preserved for backward compatibility
    path("razorpay/webhook/<int:vendor_id>/", razorpay_webhook, name="payments-razorpay-webhook"),
    path("", include(router.urls)),
]
