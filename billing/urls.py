# full path: ~/myproject/khatapro/billing/urls.py

from django.urls import path, include
from . import views
from wallet import dashboard_views as wallet_dashboard_views

app_name = "billing"

urlpatterns = [
    # Plan selection and dashboard
    path("dashboard/", views.dashboard, name="dashboard"),                  # /billing/dashboard/
    path("commerce-dashboard/", views.commerce_dashboard, name="commerce_dashboard"),

    # Linked user management (Billing Dashboard)
    path("users/", views.users_manage, name="users_manage"),
    path("users/create/", views.users_create, name="users_create"),
    path("users/<int:user_id>/edit/", views.users_edit, name="users_edit"),
    path("users/<int:user_id>/rbac/matrix/", views.rbac_matrix, name="rbac_matrix"),
    path("users/<int:user_id>/rbac/permissions/", views.rbac_permissions, name="rbac_permissions"),
    path("users/<int:user_id>/rbac/bulk/", views.rbac_bulk, name="rbac_bulk"),
    path("users/<int:user_id>/rbac/reset/", views.rbac_reset, name="rbac_reset"),
    path("users/<int:user_id>/rbac/role/", views.rbac_role, name="rbac_role"),
    path("users/<int:user_id>/", views.users_detail, name="users_detail"),
    path("impersonate/stop/", views.impersonate_stop, name="impersonate_stop"),

    # Payment related
    path("payment-success/<int:plan_id>/", views.payment_success, name="payment-success"),
    path("checkout/", views.checkout, name="checkout"),
    path("public-checkout/", views.public_checkout, name="public-checkout"),
    path("razorpay/verify/", views.razorpay_verify, name="razorpay-verify"),
    path("choose-plan/", views.choose_plan, name="choose_plan"),
    path("upgrade/", views.upgrade_plan, name="upgrade_plan"),
    path("plan-management/", views.plan_management, name="plan_management"),
    path("upgrade/start/<int:plan_id>/", views.start_upgrade, name="start_upgrade"),
    path("history/", views.billing_history, name="billing_history"),

    # Admin feature matrix
    path("admin/feature-matrix/", views.feature_matrix, name="feature_matrix"),
    path("admin/feature-matrix/save/", views.feature_matrix_save, name="feature_matrix_save"),

    # Central Wallet (Step 27)
    path("wallet/", include([
        path("", wallet_dashboard_views.central_wallet_dashboard, name="wallet_dashboard"),
        path("recharge/checkout/", wallet_dashboard_views.wallet_recharge_checkout, name="wallet_recharge_checkout"),
        path("recharge/confirm/", wallet_dashboard_views.wallet_recharge_confirm, name="wallet_recharge_confirm"),
        path("recharge/webhook/razorpay/", wallet_dashboard_views.wallet_recharge_webhook, name="wallet_recharge_webhook"),
        path("settings/update/", wallet_dashboard_views.wallet_settings_update, name="wallet_settings_update"),
        path("statement/export/", wallet_dashboard_views.wallet_statement_export, name="wallet_statement_export"),
        path("demo/execute/", wallet_dashboard_views.demo_service_execute, name="wallet_demo_service_execute"),
    ])),



    # Webhook handlers (for gateways like Razorpay, PhonePe, Paytm etc.)
    #path("webhook/<str:provider>/", views.gateway_webhook, name="gateway_webhook"),
]
