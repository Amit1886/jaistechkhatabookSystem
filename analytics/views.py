import csv
from datetime import datetime
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from rest_framework import permissions, viewsets

from .models import CreditRiskScore, ProductVelocity, SalesAnalyticsSnapshot, SalesmanPerformance
from .serializers import (
    CreditRiskScoreSerializer,
    ProductVelocitySerializer,
    SalesAnalyticsSnapshotSerializer,
    SalesmanPerformanceSerializer,
)
from .services.analytics_engine import BusinessAnalyticsEngine, get_date_range, quantize_money, quantize_qty


# ==========================================
# DRF ViewSets (Preserving Existing API)
# ==========================================

class SalesAnalyticsSnapshotViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SalesAnalyticsSnapshot.objects.all()
    serializer_class = SalesAnalyticsSnapshotSerializer
    permission_classes = [permissions.IsAuthenticated]


class ProductVelocityViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ProductVelocity.objects.select_related("product").all()
    serializer_class = ProductVelocitySerializer
    permission_classes = [permissions.IsAuthenticated]


class SalesmanPerformanceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SalesmanPerformance.objects.select_related("user").all()
    serializer_class = SalesmanPerformanceSerializer
    permission_classes = [permissions.IsAuthenticated]


class CreditRiskScoreViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CreditRiskScore.objects.select_related("user").all()
    serializer_class = CreditRiskScoreSerializer
    permission_classes = [permissions.IsAuthenticated]


# ==========================================
# Full-Stack Business Analytics Web Views
# ==========================================

def _get_engine(request):
    preset = request.GET.get("preset", "this_month")
    start_str = request.GET.get("start_date")
    end_str = request.GET.get("end_date")
    start_date, end_date = get_date_range(preset, start_str, end_str)
    engine = BusinessAnalyticsEngine(request.user, start_date, end_date)
    return engine, preset, start_date, end_date


@login_required
def dashboard_view(request):
    """Executive Business Analytics Dashboard with 6 KPI cards, trends, and charts."""
    engine, preset, start_date, end_date = _get_engine(request)
    summary = engine.get_dashboard_summary()
    return render(request, "analytics/dashboard.html", {
        "summary": summary,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "dashboard",
    })


@login_required
def sales_analytics_view(request):
    """Detailed Sales Analytics drilldown view."""
    engine, preset, start_date, end_date = _get_engine(request)
    sales = engine.get_sales_analytics()
    return render(request, "analytics/sales_analytics.html", {
        "sales": sales,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "sales",
    })


@login_required
def purchase_analytics_view(request):
    """Purchase Analytics & Supplier Breakdown view."""
    engine, preset, start_date, end_date = _get_engine(request)
    purchases = engine.get_purchase_analytics()
    return render(request, "analytics/purchase_analytics.html", {
        "purchases": purchases,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "purchases",
    })


@login_required
def inventory_analytics_view(request):
    """Inventory valuation, WAC unit cost, stock movement, dead stock."""
    engine, preset, start_date, end_date = _get_engine(request)
    inventory = engine.get_inventory_analytics()
    return render(request, "analytics/inventory_analytics.html", {
        "inventory": inventory,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "inventory",
    })


@login_required
def product_profitability_view(request):
    """Product Profitability, COGS, Gross Profit, and GP Margin ranking."""
    engine, preset, start_date, end_date = _get_engine(request)
    profitability = engine.get_product_profitability()
    return render(request, "analytics/product_profitability.html", {
        "profitability": profitability,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "profitability",
    })


@login_required
def expense_analytics_view(request):
    """Expense analytics by category, direct vs operating expenses."""
    engine, preset, start_date, end_date = _get_engine(request)
    expenses = engine.get_expense_analytics()
    return render(request, "analytics/expense_analytics.html", {
        "expenses": expenses,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "expenses",
    })


@login_required
def profit_loss_view(request):
    """Standard Profit & Loss Statement (Net Sales, COGS, Gross/Operating/Net Profit)."""
    engine, preset, start_date, end_date = _get_engine(request)
    pnl = engine.get_profit_and_loss()
    return render(request, "analytics/profit_loss.html", {
        "pnl": pnl,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "pnl",
    })


@login_required
def cash_flow_view(request):
    """Cash Flow Analytics (Real cash/bank inflows vs outflows)."""
    engine, preset, start_date, end_date = _get_engine(request)
    cash = engine.get_cash_flow_analytics()
    return render(request, "analytics/cash_flow.html", {
        "cash": cash,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "cash_flow",
    })


@login_required
def stock_alerts_view(request):
    """Low Stock & Reorder Suggestions view."""
    engine, preset, start_date, end_date = _get_engine(request)
    inventory = engine.get_inventory_analytics()
    return render(request, "analytics/stock_alerts.html", {
        "inventory": inventory,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "alerts",
    })


@login_required
def business_advisor_view(request):
    """AI Business Advisor & Heuristic Recommendation view."""
    engine, preset, start_date, end_date = _get_engine(request)
    insights = engine.get_business_advisor_insights()
    summary = engine.get_dashboard_summary()
    return render(request, "analytics/business_advisor.html", {
        "insights": insights,
        "summary": summary,
        "preset": preset,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "active_tab": "advisor",
    })


# ==========================================
# Export Reports (CSV & JSON)
# ==========================================

@login_required
def export_analytics_report(request, report_type: str):
    """
    Exports analytics data as CSV download.
    report_type: 'sales', 'purchases', 'inventory', 'profitability', 'pnl', 'cash_flow', 'stock_alerts'
    """
    engine, preset, start_date, end_date = _get_engine(request)
    filename = f"analytics_{report_type}_{start_date.isoformat()}_{end_date.isoformat()}.csv"

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)

    if report_type == "sales":
        data = engine.get_sales_analytics()
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Gross Sales (INR)", data["gross_sales"]])
        writer.writerow(["Net Sales (INR)", data["net_sales"]])
        writer.writerow(["Total Tax (INR)", data["total_tax"]])
        writer.writerow(["Total Discounts (INR)", data["total_discount"]])
        writer.writerow(["Returns (INR)", data["returns"]])
        writer.writerow(["Invoices Count", data["total_invoices_count"]])
        writer.writerow(["Avg Invoice Value (INR)", data["avg_invoice_val"]])
        writer.writerow([])
        writer.writerow(["Top Selling Products"])
        writer.writerow(["Product ID", "Product Name", "Category", "Quantity Sold", "Revenue (INR)"])
        for p in data["top_products"]:
            writer.writerow([p["product_id"], p["name"], p["category"], p["qty"], p["revenue"]])

    elif report_type == "inventory":
        data = engine.get_inventory_analytics()
        writer.writerow(["Product ID", "Product Name", "SKU", "Category", "Stock", "Min Stock", "Unit", "Selling Price", "Unit Cost", "Stock Valuation", "Reorder Suggestion"])
        for item in data["items"]:
            writer.writerow([
                item["id"], item["name"], item["sku"], item["category"],
                item["stock"], item["min_stock"], item["unit"],
                item["selling_price"], item["unit_cost"], item["valuation"], item["reorder_suggestion"]
            ])

    elif report_type == "profitability":
        data = engine.get_product_profitability()
        writer.writerow(["Product ID", "Product Name", "Quantity Sold", "Revenue (INR)", "COGS (INR)", "Gross Profit (INR)", "Margin (%)"])
        for p in data["products"]:
            writer.writerow([p["product_id"], p["name"], p["qty_sold"], p["revenue"], p["cogs"], p["gross_profit"], p["margin_percent"]])

    elif report_type == "pnl":
        data = engine.get_profit_and_loss()
        writer.writerow(["P&L Line Item", "Amount (INR)", "Margin (%)"])
        writer.writerow(["Net Sales Revenue", data["net_sales"], "100.00%"])
        writer.writerow(["Cost of Goods Sold (COGS)", data["cogs"], ""])
        writer.writerow(["Gross Profit", data["gross_profit"], f"{data['gross_profit_margin']}%"])
        writer.writerow(["Operating Expenses", data["operating_expenses"], ""])
        writer.writerow(["Operating Profit (EBITDA)", data["operating_profit"], f"{data['operating_profit_margin']}%"])
        writer.writerow(["Total Expenses", data["total_expenses"], ""])
        writer.writerow(["Net Profit", data["net_profit"], f"{data['net_profit_margin']}%"])

    elif report_type == "cash_flow":
        data = engine.get_cash_flow_analytics()
        writer.writerow(["Cash Flow Line Item", "Amount (INR)"])
        writer.writerow(["Total Cash Inflows", data["total_inflows"]])
        writer.writerow(["Total Cash Outflows", data["total_outflows"]])
        writer.writerow(["Net Cash Flow", data["net_cash_flow"]])
        writer.writerow([])
        writer.writerow(["Inflows by Payment Method"])
        for m in data["inflow_by_method"]:
            writer.writerow([m["method"], m["amount"]])

    elif report_type == "stock_alerts":
        data = engine.get_inventory_analytics()
        writer.writerow(["Alert Type", "Product Name", "Current Stock", "Min Stock", "Reorder Suggestion"])
        for item in data["out_of_stock_items"]:
            writer.writerow(["OUT OF STOCK", item["name"], item["stock"], item["min_stock"], item["reorder_suggestion"]])
        for item in data["low_stock_items"]:
            writer.writerow(["LOW STOCK", item["name"], item["stock"], item["min_stock"], item["reorder_suggestion"]])
        for item in data["dead_stock_items"]:
            writer.writerow(["DEAD STOCK", item["name"], item["stock"], item["min_stock"], 0])

    else:
        writer.writerow(["Report type not recognized"])

    return response


@login_required
def api_dashboard_summary(request):
    """JSON API endpoint returning complete dashboard summary."""
    engine, preset, start_date, end_date = _get_engine(request)
    summary = engine.get_dashboard_summary()
    return JsonResponse(summary, safe=False)
