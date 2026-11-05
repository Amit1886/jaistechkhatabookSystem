from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    POSHoldBillViewSet,
    POSReprintLogViewSet,
    POSSessionViewSet,
    POSTerminalViewSet,
    catalog,
    checkout,
    customers,
    gateway_callback,
    gateway_intent,
    payment_status,
    pos_dashboard_view,
    pos_counters_list_view,
    pos_counter_create_or_edit_view,
    pos_counter_toggle_active_view,
    pos_shifts_list_view,
    pos_open_shift_api,
    pos_close_shift_api,
    pos_cash_movement_api,
    pos_customer_display_view,
    pos_customer_display_poll_api,
    pos_customer_display_update_api,
    pos_receipt_print_api,
)

router = DefaultRouter()
router.register("terminals", POSTerminalViewSet, basename="pos-terminal")
router.register("sessions", POSSessionViewSet, basename="pos-session")
router.register("hold-bills", POSHoldBillViewSet, basename="pos-hold")
router.register("reprint-logs", POSReprintLogViewSet, basename="pos-reprint")

urlpatterns = [
    # API endpoints
    path("catalog/", catalog, name="pos-catalog"),
    path("customers/", customers, name="pos-customers"),
    path("checkout/", checkout, name="pos-checkout"),
    path("gateway-intent/", gateway_intent, name="pos-gateway-intent"),
    path("gateway-callback/", gateway_callback, name="pos-gateway-callback"),
    path("payment-status/<int:transaction_id>/", payment_status, name="pos-payment-status"),

    # Step 35 POS Management & Operations UI
    path("dashboard/", pos_dashboard_view, name="dashboard"),
    path("counters/", pos_counters_list_view, name="counter_list"),
    path("counters/create/", pos_counter_create_or_edit_view, name="counter_create"),
    path("counters/<int:pk>/edit/", pos_counter_create_or_edit_view, name="counter_edit"),
    path("counters/<int:pk>/toggle/", pos_counter_toggle_active_view, name="counter_toggle"),
    path("shifts/", pos_shifts_list_view, name="shifts_list"),

    # Shift & Cash Drawer APIs
    path("api/shift/open/", pos_open_shift_api, name="api_open_shift"),
    path("api/shift/close/", pos_close_shift_api, name="api_close_shift"),
    path("api/cash/movement/", pos_cash_movement_api, name="api_cash_movement"),

    # Customer Display
    path("display/<int:terminal_id>/", pos_customer_display_view, name="customer_display"),
    path("display/<int:terminal_id>/poll/", pos_customer_display_poll_api, name="api_customer_display_poll"),
    path("api/display/update/", pos_customer_display_update_api, name="api_customer_display_update"),

    # Receipt Print Fallback
    path("api/receipt/print/", pos_receipt_print_api, name="api_receipt_print"),

    path("", include(router.urls)),
]
