from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "analytics"

router = DefaultRouter()
router.register("snapshots", views.SalesAnalyticsSnapshotViewSet, basename="analytics-snapshot")
router.register("product-velocity", views.ProductVelocityViewSet, basename="analytics-product-velocity")
router.register("salesman-performance", views.SalesmanPerformanceViewSet, basename="analytics-salesman")
router.register("credit-risk", views.CreditRiskScoreViewSet, basename="analytics-credit-risk")

urlpatterns = [
    # Full-Stack Business Analytics Web Views
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("sales/", views.sales_analytics_view, name="sales_analytics"),
    path("purchases/", views.purchase_analytics_view, name="purchase_analytics"),
    path("inventory/", views.inventory_analytics_view, name="inventory_analytics"),
    path("profitability/", views.product_profitability_view, name="product_profitability"),
    path("expenses/", views.expense_analytics_view, name="expense_analytics"),
    path("profit-loss/", views.profit_loss_view, name="profit_loss"),
    path("cash-flow/", views.cash_flow_view, name="cash_flow"),
    path("stock-alerts/", views.stock_alerts_view, name="stock_alerts"),
    path("business-advisor/", views.business_advisor_view, name="business_advisor"),
    path("export/<str:report_type>/", views.export_analytics_report, name="export_report"),
    path("api/dashboard-summary/", views.api_dashboard_summary, name="api_dashboard_summary"),

    # API router
    path("api/", include(router.urls)),
]
