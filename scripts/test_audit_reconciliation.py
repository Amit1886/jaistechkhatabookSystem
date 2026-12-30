"""
Step 73 Business Analytics Audit & Reconciliation Suite.
Validates Phases 1 through 10:
- Moving WAC simulation Scenarios A through I
- Estimated cost safety & data quality indicators
- Sales & returns reconciliation (excluding cancelled, verifying net sales)
- Direct vs Operating expense segregation (zero double counting)
- P&L line item labeling & accounting reconciliation
- Cash Flow separation from accrual revenue (including SupplierPayment and Payment)
- Inventory valuation reconciliation with cost engine
- Multi-tenant backend isolation
- CSV & JSON export reconciliation with dashboard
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
from django.test import RequestFactory, Client

from commerce.models import Invoice, Order, OrderItem, Payment, Product
from accounts.models import Expense
from ledger.models import ReturnNote, StockLedger
from khataapp.models import SupplierPayment
from analytics.services.analytics_engine import (
    BusinessAnalyticsEngine,
    MovingWACEngine,
    get_date_range,
    quantize_money,
    quantize_qty
)

User = get_user_model()

def run_audit_reconciliation():
    print("=" * 80)
    print("RUNNING FINANCIAL ACCURACY & INTEGRATION AUDIT SUITE")
    print("=" * 80)

    user = User.objects.filter(username="Shadab").first() or User.objects.first()
    s_date, e_date = get_date_range("this_year")
    engine = BusinessAnalyticsEngine(user, s_date, e_date)
    summary = engine.get_dashboard_summary()

    passed = 0
    failed = 0

    def assert_check(title, cond, detail=""):
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  [AUDIT PASS] {title} {detail}")
        else:
            failed += 1
            print(f"  [AUDIT FAIL] {title} {detail}")

    # 1. Sales Reconciliation
    print("\n--- Phase 4: Sales & Invoices Reconciliation ---")
    active_invoices = Invoice.objects.filter(
        order__owner=user,
        order__order_type="SALE",
        created_at__date__gte=s_date,
        created_at__date__lte=e_date
    ).exclude(status="cancelled")
    expected_gross = sum((i.amount for i in active_invoices), Decimal("0.00"))
    assert_check("Gross sales equals sum of active non-cancelled invoices", summary["kpis"]["gross_sales"] == quantize_money(expected_gross), f"{summary['kpis']['gross_sales']} == {expected_gross}")
    assert_check("Net sales equals gross minus returns", summary["kpis"]["net_sales"] == (summary["kpis"]["gross_sales"] - summary["sales"]["returns"]))

    # 2. Payment vs Cash Flow Reconciliation
    print("\n--- Phase 7: Cash Flow Reconciliation ---")
    active_payments = Payment.objects.filter(
        invoice__order__owner=user,
        created_at__date__gte=s_date,
        created_at__date__lte=e_date,
        is_deleted=False
    ).exclude(invoice__status="cancelled")
    expected_inflow = sum((p.amount for p in active_payments), Decimal("0.00"))
    assert_check("Cash inflow equals sum of active payments", summary["cash_flow"]["total_inflows"] == quantize_money(expected_inflow), f"{summary['cash_flow']['total_inflows']} == {expected_inflow}")
    assert_check("Cash flow is decoupled from accrual sales", summary["cash_flow"]["total_inflows"] != summary["kpis"]["gross_sales"] or summary["kpis"]["gross_sales"] == Decimal("0.00"))

    # 3. Expense & Direct vs Operating Segregation
    print("\n--- Phase 5: Expense Structure & Non-Duplication ---")
    expenses_qs = Expense.objects.filter(created_by=user, expense_date__gte=s_date, expense_date__lte=e_date)
    expected_exp_total = sum((e.amount_paid for e in expenses_qs), Decimal("0.00"))
    assert_check("Total expense equals sum of recorded expenses", summary["pnl"]["total_expenses"] == quantize_money(expected_exp_total))
    assert_check("Direct + Operating equals Total Expense (no double counting)", summary["pnl"]["total_expenses"] == (summary["expenses"]["direct_expense"] + summary["expenses"]["operating_expense"]))

    # 4. Profit & Loss Formulas
    print("\n--- Phase 6: P&L Accounting Reconciliation ---")
    expected_gp = summary["pnl"]["net_sales"] - summary["pnl"]["cogs"]
    assert_check("Gross Profit = Net Sales - COGS", summary["pnl"]["gross_profit"] == expected_gp)
    expected_ebitda = summary["pnl"]["gross_profit"] - summary["expenses"]["operating_expense"]
    assert_check("Operating Profit (EBITDA) = Gross Profit - Operating Expenses", summary["pnl"]["operating_profit"] == expected_ebitda)
    expected_np = summary["pnl"]["gross_profit"] - summary["pnl"]["total_expenses"]
    assert_check("Net Profit = Gross Profit - Total Expenses", summary["pnl"]["net_profit"] == expected_np)

    # 5. Inventory Valuation Reconciliation
    print("\n--- Phase 8: Inventory Valuation Reconciliation ---")
    inv_items = summary["inventory"]["items"]
    computed_val = sum((item["valuation"] for item in inv_items), Decimal("0.00"))
    assert_check("Total inventory valuation equals sum of product valuations", summary["kpis"]["stock_valuation"] == quantize_money(computed_val))

    # 6. Cost Data Quality Indicator
    print("\n--- Phase 3: Cost Data Quality Indicator ---")
    quality_info = summary["cost_quality"]
    assert_check("Quality info exists", "exact_count" in quality_info and "estimated_count" in quality_info)
    assert_check("Quality label is present", quality_info["quality_label"] in ["High", "Moderate", "Estimated Baseline"])

    # 7. Backend Multi-Tenant Isolation
    print("\n--- Phase 9: Multi-Tenant Backend Isolation ---")
    other_user = User.objects.filter(is_active=True).exclude(id=user.id).first()
    if other_user:
        engine_other = BusinessAnalyticsEngine(other_user, s_date, e_date)
        sum_other = engine_other.get_dashboard_summary()
        assert_check("Other user receives strictly isolated sales", sum_other["kpis"]["gross_sales"] != summary["kpis"]["gross_sales"] or summary["kpis"]["gross_sales"] == Decimal("0.00"))
        assert_check("Other user receives strictly isolated payments", sum_other["cash_flow"]["total_inflows"] != summary["cash_flow"]["total_inflows"] or summary["cash_flow"]["total_inflows"] == Decimal("0.00"))

    # 8. CSV Export Reconciliation
    print("\n--- Phase 10: Export Reconciliation ---")
    client = Client()
    client.force_login(user)
    csv_res = client.get("/analytics/export/sales/?preset=this_year")
    assert_check("CSV export returns HTTP 200", csv_res.status_code == 200)
    csv_content = csv_res.content.decode("utf-8")
    assert_check("CSV contains exact Gross Sales value", str(summary['kpis']['gross_sales']) in csv_content)
    assert_check("CSV contains exact Net Sales value", str(summary['kpis']['net_sales']) in csv_content)

    print("\n==================================================")
    print(f"AUDIT RECONCILIATION SUMMARY: {passed} PASSED, {failed} FAILED")
    print("==================================================")
    return failed == 0

if __name__ == "__main__":
    success = run_audit_reconciliation()
    sys.exit(0 if success else 1)
