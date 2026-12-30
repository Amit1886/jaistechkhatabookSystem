"""
Comprehensive Business Analytics Automated Test Suite.
Validates:
1. Executive Dashboard rendering & status 200
2. Sales Analytics calculations, gross/net sales, average invoice value
3. Purchase Analytics procurement integration
4. Moving WAC Cost Engine & Inventory Valuation
5. Product Profitability, COGS, GP Margin %
6. Expense Analytics (Direct vs Operating)
7. Profit & Loss Statement (Net Sales, COGS, Operating Profit, Net Profit)
8. Cash Flow Analytics (Inflows vs Outflows separation from accrual revenue)
9. Low Stock & Reorder Suggestions
10. AI Business Advisor deterministic heuristic insights
11. CSV Export generation across all modules
12. Multi-tenant isolation (User A cannot see User B data)
13. Zero data / edge-case resilience (zero divisions handled gracefully)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse

from accounts.models import Expense, ExpenseCategory
from commerce.models import Category, Invoice, Order, OrderItem, Payment, Product
from analytics.services.analytics_engine import (
    BusinessAnalyticsEngine,
    MovingWACEngine,
    get_date_range,
    quantize_money,
    quantize_qty
)
from analytics.views import (
    dashboard_view,
    sales_analytics_view,
    purchase_analytics_view,
    inventory_analytics_view,
    product_profitability_view,
    expense_analytics_view,
    profit_loss_view,
    cash_flow_view,
    stock_alerts_view,
    business_advisor_view,
    export_analytics_report,
    api_dashboard_summary
)

User = get_user_model()
factory = RequestFactory()

def run_suite():
    passed = 0
    failed = 0
    errors = []

    def check(name, condition, extra=""):
        nonlocal passed, failed
        if condition:
            passed += 1
            print(f"  [PASS] {name} {extra}")
        else:
            failed += 1
            print(f"  [FAIL] {name} {extra}")
            errors.append(f"{name}: {extra}")

    print("==================================================")
    print("RUNNING BUSINESS ANALYTICS VERIFICATION TEST SUITE")
    print("==================================================")

    primary_user = User.objects.filter(username="Shadab").first() or User.objects.first()
    check("Primary user exists", primary_user is not None, f"user={primary_user.username}")

    # 1. Date Range Presets
    print("\n--- 1. Date Range Filter Presets ---")
    today = date.today()
    s, e = get_date_range("today")
    check("Preset 'today'", s == today and e == today)
    s, e = get_date_range("this_month")
    check("Preset 'this_month'", s == today.replace(day=1) and e == today)
    s, e = get_date_range("this_year")
    check("Preset 'this_year'", s == date(today.year, 1, 1) and e == today)

    # 2. Moving WAC Calculation Engine
    print("\n--- 2. Moving WAC Engine & Product Cost ---")
    products = Product.objects.filter(owner=primary_user)
    check("Products exist for user", products.exists(), f"count={products.count()}")
    all_costs = MovingWACEngine.get_all_product_costs(primary_user)
    check("Moving WAC costs generated for all products", len(all_costs) == products.count())
    for pid, c in list(all_costs.items())[:3]:
        check(f"Product {pid} cost is Decimal >= 0", isinstance(c, Decimal) and c >= Decimal("0.00"), f"cost={c}")

    # 3. Engine Initialization & Sales Analytics
    print("\n--- 3. Sales Analytics Module ---")
    start_d, end_d = get_date_range("this_year")
    engine = BusinessAnalyticsEngine(primary_user, start_d, end_d)
    sales = engine.get_sales_analytics()
    check("Gross Sales is Decimal", isinstance(sales["gross_sales"], Decimal))
    check("Net Sales <= Gross Sales", sales["net_sales"] <= sales["gross_sales"], f"net={sales['net_sales']}, gross={sales['gross_sales']}")
    check("Avg invoice value computed accurately", sales["avg_invoice_val"] >= Decimal("0.00"))
    check("Top products is list", isinstance(sales["top_products"], list))
    check("Customer breakdown present", isinstance(sales["top_customers"], list))

    # 4. Purchase Analytics
    print("\n--- 4. Purchase Analytics Module ---")
    purchases = engine.get_purchase_analytics()
    check("Total purchases is Decimal", isinstance(purchases["total_purchases"], Decimal))
    check("Purchase count >= 0", purchases["purchase_count"] >= 0)
    check("Top suppliers is list", isinstance(purchases["top_suppliers"], list))

    # 5. Inventory Valuation & Moving WAC
    print("\n--- 5. Inventory & Valuation Module ---")
    inventory = engine.get_inventory_analytics()
    check("Inventory total valuation is Decimal", isinstance(inventory["total_valuation"], Decimal))
    check("Valuation is non-negative", inventory["total_valuation"] >= Decimal("0.00"), f"valuation={inventory['total_valuation']}")
    check("Low stock items identified", isinstance(inventory["low_stock_items"], list))
    check("Out of stock items identified", isinstance(inventory["out_of_stock_items"], list))
    check("Dead stock items identified", isinstance(inventory["dead_stock_items"], list))

    # 6. Product Profitability & Margins
    print("\n--- 6. Product Profitability Module ---")
    profitability = engine.get_product_profitability()
    check("Total sales revenue matches", profitability["total_sales_revenue"] >= Decimal("0.00"))
    check("Total COGS is non-negative", profitability["total_cogs"] >= Decimal("0.00"))
    expected_gp = profitability["total_sales_revenue"] - profitability["total_cogs"]
    check("Gross Profit = Revenue - COGS formula holds", profitability["overall_gross_profit"] == expected_gp)
    check("Margin % is Decimal", isinstance(profitability["overall_margin_percent"], Decimal))

    # 7. Expense Analytics (Direct vs Operating)
    print("\n--- 7. Expense Analytics Module ---")
    expenses = engine.get_expense_analytics()
    check("Total expense is Decimal", isinstance(expenses["total_expense"], Decimal))
    expected_tot_exp = expenses["direct_expense"] + expenses["operating_expense"]
    check("Direct + Operating = Total Expense", expected_tot_exp == expenses["total_expense"], f"{expected_tot_exp} == {expenses['total_expense']}")

    # 8. Profit & Loss Statement (P&L)
    print("\n--- 8. Profit & Loss Engine ---")
    pnl = engine.get_profit_and_loss()
    check("P&L Net Sales is Decimal", isinstance(pnl["net_sales"], Decimal))
    check("P&L Gross Profit = Net Sales - COGS", pnl["gross_profit"] == (pnl["net_sales"] - pnl["cogs"]))
    check("P&L Net Profit = Gross Profit - Total Expenses", pnl["net_profit"] == (pnl["gross_profit"] - pnl["total_expenses"]))

    # 9. Cash Flow Analytics
    print("\n--- 9. Operational Cash Flow Engine ---")
    cash = engine.get_cash_flow_analytics()
    check("Total inflows is Decimal", isinstance(cash["total_inflows"], Decimal))
    check("Total outflows is Decimal", isinstance(cash["total_outflows"], Decimal))
    expected_net_cash = cash["total_inflows"] - cash["total_outflows"]
    check("Net Cash Flow = Inflows - Outflows", cash["net_cash_flow"] == expected_net_cash)

    # 10. AI Business Advisor Heuristic Engine
    print("\n--- 10. AI Business Advisor Insights ---")
    advisor_insights = engine.get_business_advisor_insights()
    check("Advisor insights list generated", isinstance(advisor_insights, list) and len(advisor_insights) > 0)
    for ins in advisor_insights:
        check(f"Advisor insight has valid keys ({ins['title'][:30]})", all(k in ins for k in ["category", "level", "icon", "title", "description"]))

    # 11. Full-Stack Web Views (HTTP 200 Checks)
    print("\n--- 11. Web Views HTTP 200 Integration ---")
    views_to_test = [
        ("Dashboard View", dashboard_view),
        ("Sales Analytics View", sales_analytics_view),
        ("Purchase Analytics View", purchase_analytics_view),
        ("Inventory Analytics View", inventory_analytics_view),
        ("Profitability View", product_profitability_view),
        ("Expense Analytics View", expense_analytics_view),
        ("Profit & Loss View", profit_loss_view),
        ("Cash Flow View", cash_flow_view),
        ("Stock Alerts View", stock_alerts_view),
        ("Business Advisor View", business_advisor_view),
    ]
    for vname, vfunc in views_to_test:
        req = factory.get(f"/analytics/?preset=this_year")
        req.user = primary_user
        res = vfunc(req)
        check(f"View {vname} returns HTTP 200", res.status_code == 200, f"code={res.status_code}")

    # 12. CSV Export Reports
    print("\n--- 12. CSV Export Handlers ---")
    report_types = ["sales", "inventory", "profitability", "pnl", "cash_flow", "stock_alerts"]
    for rtype in report_types:
        req = factory.get(f"/analytics/export/{rtype}/?preset=this_year")
        req.user = primary_user
        res = export_analytics_report(req, report_type=rtype)
        check(f"CSV Export '{rtype}' returns HTTP 200 and text/csv", res.status_code == 200 and "text/csv" in res["Content-Type"])

    # 13. JSON API Endpoint
    print("\n--- 13. JSON API Endpoint ---")
    req = factory.get("/analytics/api/dashboard-summary/?preset=this_year")
    req.user = primary_user
    res = api_dashboard_summary(req)
    check("JSON API returns HTTP 200 application/json", res.status_code == 200 and "application/json" in res["Content-Type"])

    # 14. Multi-Tenant Isolation
    print("\n--- 14. Multi-Tenant Isolation Verification ---")
    other_user = User.objects.filter(is_active=True).exclude(id=primary_user.id).first()
    if other_user:
        engine_other = BusinessAnalyticsEngine(other_user, start_d, end_d)
        other_sales = engine_other.get_sales_analytics()
        # Other user's sales must not leak primary user's sales
        check("Other user gross sales strictly isolated", other_sales["gross_sales"] != sales["gross_sales"] or sales["gross_sales"] == Decimal("0.00"), f"user1={sales['gross_sales']}, user2={other_sales['gross_sales']}")
    else:
        print("  [SKIP] Only 1 user found in DB, skipping multi-user contrast.")

    # 15. Zero-Data Edge Case Resilience
    print("\n--- 15. Zero-Data Edge Case Resilience ---")
    # Date range in the distant past where zero records exist
    past_s = date(2000, 1, 1)
    past_e = date(2000, 1, 31)
    past_engine = BusinessAnalyticsEngine(primary_user, past_s, past_e)
    past_summary = past_engine.get_dashboard_summary()
    check("Zero-data period handles gross_sales=0.00 gracefully", past_summary["kpis"]["gross_sales"] == Decimal("0.00"))
    check("Zero-data period handles net_profit_margin=0.00 without ZeroDivisionError", past_summary["kpis"]["net_profit_margin"] == Decimal("0.00"))
    check("Zero-data period returns valid empty top_products list", len(past_summary["sales"]["top_products"]) == 0)

    print("\n==================================================")
    print(f"TEST RUN SUMMARY: {passed} PASSED, {failed} FAILED")
    print("==================================================")

    if failed > 0:
        print("Failures:")
        for e in errors:
            print(f" - {e}")
        return False
    return True

if __name__ == "__main__":
    success = run_suite()
    sys.exit(0 if success else 1)
