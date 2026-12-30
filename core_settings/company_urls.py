"""
URL configuration for Company Management Center.
"""
from django.urls import path
from . import company_views
from . import communication_views

app_name = "company"

urlpatterns = [
    path("", company_views.company_overview_view, name="overview"),
    path("overview/", company_views.company_overview_view, name="overview_alias"),
    path("profile/", company_views.company_profile_view, name="profile"),
    path("create/", company_views.company_create_view, name="create"),
    path("branches/", company_views.company_branches_view, name="branches"),
    path("users/", company_views.company_users_view, name="users"),
    path("roles/", company_views.company_roles_view, name="roles"),
    path("reports/", company_views.company_reports_view, name="reports"),
    path("subscriptions/", company_views.company_subscriptions_view, name="subscriptions"),

    # Real-Time Company Communication Center
    path("communication/", communication_views.communication_hub_view, name="communication"),
    path("communication/search/", communication_views.search_messages_api, name="search_messages"),
    path("communication/call/start/", communication_views.call_start_api, name="call_start"),
    path("communication/call/token/", communication_views.call_token_api, name="call_token"),
    path("communication/call/<uuid:session_id>/end/", communication_views.call_end_api, name="call_end"),
    path("communication/calls/history/", communication_views.call_history_api, name="call_history"),
    path("communication/send/", communication_views.send_message_api, name="send_message"),
    path("communication/message/<uuid:message_id>/edit/", communication_views.edit_message_api, name="edit_message"),
    path("communication/message/<uuid:message_id>/delete/", communication_views.delete_message_api, name="delete_message"),
    path("communication/message/<uuid:message_id>/pin/", communication_views.pin_message_api, name="pin_message"),
    path("communication/notifications/", communication_views.notifications_list_api, name="notifications_list"),
    path("communication/notifications/mark-read/", communication_views.notifications_mark_read_api, name="notifications_mark_read"),
    path("communication/notifications/preferences/", communication_views.notifications_preferences_api, name="notifications_preferences"),
    path("communication/call/ice-config/", communication_views.call_ice_config_api, name="call_ice_config"),
    path("communication/message/<uuid:message_id>/react/", communication_views.toggle_reaction_api, name="toggle_reaction"),
    path("communication/attachment/<int:attachment_id>/download/", communication_views.download_attachment_api, name="download_attachment"),
    path("communication/direct/", communication_views.start_direct_chat_api, name="start_direct"),
    path("communication/group/create/", communication_views.create_group_channel_api, name="create_group"),
    path("communication/contact/toggle/", communication_views.toggle_saved_contact_api, name="toggle_saved_contact"),

    # Dynamic Multi-Tenant Payment Gateway Manager
    path("payment-gateways/", company_views.payment_gateways_list_view, name="payment_gateways"),
    path("payment-gateways/<str:provider>/", company_views.payment_gateway_configure_view, name="payment_gateway_configure"),
    path("payment-gateways/<str:provider>/test/", company_views.payment_gateway_test_view, name="payment_gateway_test"),
    path("payment-gateways/<str:provider>/disconnect/", company_views.payment_gateway_disconnect_view, name="payment_gateway_disconnect"),

    # Global Payment Operations Center (Phase 4)
    path("payment-operations/", company_views.payment_operations_dashboard_view, name="payment_operations"),
    path("payment-operations/reconcile/<int:transaction_id>/", company_views.payment_reconcile_txn_view, name="payment_reconcile_txn"),
    path("payment-operations/refund/<int:transaction_id>/", company_views.payment_refund_txn_view, name="payment_refund_txn"),
]
