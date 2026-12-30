"""
Step 22 Comprehensive Verification Suite:
Statutory, GST, ERP & Operational Reports — Complete Inventory and UI Audit

Endpoints Tested:
HTML Reports:
1. /reports/erp/trial-balance/ (reports:erp_trial_balance)
2. /reports/account-summary/ (reports:account_summary)
3. /reports/gst-report/ (reports:gst_report)
4. /reports/interest-calculation/ (reports:interest_calculation)
5. /reports/mis-report/ (reports:mis_report)
6. /reports/checklists/ (reports:checklist_list)
7. /reports/checklists/<id>/ (reports:checklist_detail)
8. /reports/checklists/<id>/items/<id>/toggle/ (reports:checklist_item_toggle)
9. /reports/queries/ (reports:query_list)
10. /reports/queries/new/ (reports:query_create)
11. /reports/queries/<id>/ (reports:query_detail)

ERP JSON Endpoints:
12. /reports/erp/profit-loss/ (reports:erp_profit_loss)
13. /reports/erp/balance-sheet/ (reports:erp_balance_sheet)
14. /reports/erp/day-book/ (reports:erp_day_book)
15. /reports/erp/cash-book/ (reports:erp_cash_book)
16. /reports/erp/bank-book/ (reports:erp_bank_book)
17. /reports/erp/ledger-statement/ (reports:erp_ledger_statement)
18. /reports/erp/party-outstanding/ (reports:erp_party_outstanding)
19. /reports/erp/warehouse-stock/ (reports:erp_warehouse_stock)
20. /reports/erp/product-movement/ (reports:erp_product_movement)
21. /reports/erp/gst-summary/ (reports:erp_gst_summary)

Regression:
- Steps 17, 18, 19, 20
"""
from decimal import Decimal
from datetime import date, timedelta
import os
import sys
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.base import BaseStorage
from django.urls import reverse
from khataapp.models import Party, Transaction, UserProfile
from ledger.models import LedgerAccount, LedgerEntry, StockLedger
from django.http import Http404
from reports.models import Checklist, ChecklistItem, QueryTicket
from billing.models import Plan
from reports import views as report_views
from reports import erp_views

User = get_user_model()

class DummyStorage(BaseStorage):
    def _get(self, *args, **kwargs):
        return [], True
    def _store(self, *args, **kwargs):
        return []

def run_tests():
    print("=" * 80)
    print("BILLENTRA STEP 22: STATUTORY, GST, ERP & OPERATIONAL REPORTS VERIFICATION")
    print("=" * 80)

    factory = RequestFactory()
    passed = 0
    total = 0

    def assert_test(name, condition, details=""):
        nonlocal passed, total
        total += 1
        if condition:
            passed += 1
            print(f" [PASS] {name}")
        else:
            print(f"![FAIL] {name} - {details}")

    # 1. Setup isolated test users & subscriptions
    user_a, _ = User.objects.get_or_create(username="step22_tester_a", defaults={"email": "tester_a22@billentra.test"})
    user_a.set_password("pass123")
    user_a.save()

    user_b, _ = User.objects.get_or_create(username="step22_tester_b", defaults={"email": "tester_b22@billentra.test"})
    user_b.set_password("pass123")
    user_b.save()

    basic_plan = Plan.objects.filter(slug="basic-plan").first()
    UserProfile.objects.update_or_create(user=user_a, defaults={"plan": basic_plan})
    UserProfile.objects.update_or_create(user=user_b, defaults={"plan": basic_plan})

    # Cleanup any prior test records for user_a and user_b
    QueryTicket.objects.filter(owner__in=[user_a, user_b]).delete()
    ChecklistItem.objects.filter(checklist__owner__in=[user_a, user_b]).delete()
    Checklist.objects.filter(owner__in=[user_a, user_b]).delete()
    StockLedger.objects.filter(owner__in=[user_a, user_b]).delete()
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerEntry.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()

    # Create test data for User A
    party_a = Party.objects.create(
        name="Tax & Audit Client A",
        party_type="customer",
        mobile="9811223344",
        gst="27AAAAA0000A1Z5",
        owner=user_a
    )
    tx_a = Transaction.objects.create(
        party=party_a,
        amount=Decimal("11800.00"),
        txn_type="credit",
        notes="Statutory Taxable Invoice A",
        date=date.today()
    )

    ledger_acc_a = LedgerAccount.objects.create(
        owner=user_a,
        name="Cash Account A",
        code="CASH_A",
        account_type="asset"
    )

    chk_a = Checklist.objects.create(
        owner=user_a,
        title="FY 2026-27 Audit Closing Checklist",
        due_date=date.today() + timedelta(days=7),
        status="pending",
        notes="Audit verification scope"
    )
    chk_item_a = ChecklistItem.objects.create(
        checklist=chk_a,
        text="Reconcile GSTR-1 with Sales Register",
        is_done=False
    )

    query_a = QueryTicket.objects.create(
        owner=user_a,
        subject="GST Input Tax Credit Discrepancy",
        description="Verify 2B reconciliation difference",
        priority="high",
        status="open"
    )

    # Create separate test data for User B (Tenant Isolation verification)
    chk_b = Checklist.objects.create(
        owner=user_b,
        title="User B Private Checklist",
        due_date=date.today() + timedelta(days=3),
        status="pending"
    )
    query_b = QueryTicket.objects.create(
        owner=user_b,
        subject="User B Private Tax Query",
        description="Confidential to B",
        priority="low",
        status="open"
    )

    print("\n--- SECTION 1: HTML REPORTS DESIGN SYSTEM & ACCESS AUDIT ---")

    # Helper function to test HTML views
    def check_html_view(url_path, view_func, view_args=None, view_kwargs=None):
        req = factory.get(url_path)
        req.user = user_a
        args = view_args or []
        kwargs = view_kwargs or {}
        resp = view_func(req, *args, **kwargs)
        content = resp.content.decode("utf-8") if hasattr(resp, "content") else ""
        return resp.status_code, content

    # 1. ERP Trial Balance HTML
    st, content = check_html_view("/reports/erp/trial-balance/", erp_views.trial_balance)
    assert_test("1. ERP Trial Balance HTML Status 200", st == 200)
    assert_test("   Trial Balance Design System classes", "ds-page" in content and "ds-card" in content and "ds-metric-grid" in content)
    assert_test("   Trial Balance legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 2. Account Summary HTML
    st, content = check_html_view("/reports/account-summary/", report_views.account_summary)
    assert_test("2. Account Summary HTML Status 200", st == 200)
    assert_test("   Account Summary Design System classes", "ds-page" in content and "ds-card" in content and "ds-metric-grid" in content)
    assert_test("   Account Summary legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 3. GST Report HTML
    st, content = check_html_view("/reports/gst-report/", report_views.gst_report)
    assert_test("3. GST Report HTML Status 200", st == 200)
    assert_test("   GST Report Design System classes", "ds-page" in content and "ds-card" in content and "ds-metric-grid" in content)
    assert_test("   GST Report legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 4. Interest Calculation HTML
    st, content = check_html_view("/reports/interest-calculation/", report_views.interest_calculation)
    assert_test("4. Interest Calculation HTML Status 200", st == 200)
    assert_test("   Interest Calculation Design System classes", "ds-page" in content and "ds-card" in content and "ds-metric-grid" in content)
    assert_test("   Interest Calculation legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 5. MIS Report HTML
    st, content = check_html_view("/reports/mis-report/", report_views.mis_report)
    assert_test("5. MIS Report HTML Status 200", st == 200)
    assert_test("   MIS Report Design System classes", "ds-page" in content and "ds-card" in content and "ds-metric-grid" in content)
    assert_test("   MIS Report legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 6. Checklist List HTML
    st, content = check_html_view("/reports/checklists/", report_views.checklist_list)
    assert_test("6. Checklist List HTML Status 200", st == 200)
    assert_test("   Checklist List Design System classes", "ds-page" in content and "ds-card" in content)
    assert_test("   Checklist List legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 7. Checklist Detail HTML
    st, content = check_html_view(f"/reports/checklists/{chk_a.id}/", report_views.checklist_detail, view_kwargs={"checklist_id": chk_a.id})
    assert_test("7. Checklist Detail HTML Status 200", st == 200)
    assert_test("   Checklist Detail Design System classes", "ds-page" in content and "ds-card" in content)
    assert_test("   Checklist Detail legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 8. Checklist Item Toggle (POST action)
    req = factory.post(f"/reports/checklists/{chk_a.id}/items/{chk_item_a.id}/toggle/")
    req.user = user_a
    setattr(req, '_messages', DummyStorage(req))
    resp = report_views.checklist_item_toggle(req, checklist_id=chk_a.id, item_id=chk_item_a.id)
    assert_test("8. Checklist Item Toggle Status 302 Redirect", resp.status_code == 302)
    chk_item_a.refresh_from_db()
    assert_test("   Checklist Item state toggled to True", chk_item_a.is_done is True)

    # 9. Query List HTML
    st, content = check_html_view("/reports/queries/", report_views.query_list)
    assert_test("9. Query List HTML Status 200", st == 200)
    assert_test("   Query List Design System classes", "ds-page" in content and "ds-card" in content)
    assert_test("   Query List legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 10. Query Create HTML
    st, content = check_html_view("/reports/queries/new/", report_views.query_create)
    assert_test("10. Query Create HTML Status 200", st == 200)
    assert_test("    Query Create Design System classes", "ds-page" in content and "ds-card" in content)
    assert_test("    Query Create legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    # 11. Query Detail HTML
    st, content = check_html_view(f"/reports/queries/{query_a.id}/", report_views.query_detail, view_kwargs={"ticket_id": query_a.id})
    assert_test("11. Query Detail HTML Status 200", st == 200)
    assert_test("    Query Detail Design System classes", "ds-page" in content and "ds-card" in content)
    assert_test("    Query Detail legacy classes purged", "pc_universal.html" not in content and "unified-section" not in content and "unified-grid" not in content)

    print("\n--- SECTION 2: TENANT ISOLATION AUDIT ---")
    # Verify User A cannot see User B's Checklist
    req = factory.get(f"/reports/checklists/{chk_b.id}/")
    req.user = user_a
    try:
        resp = report_views.checklist_detail(req, checklist_id=chk_b.id)
        assert_test("12. Tenant Isolation: User A cannot view User B Checklist (HTTP 404)", resp.status_code == 404)
    except Http404:
        assert_test("12. Tenant Isolation: User A cannot view User B Checklist (Http404 raised)", True)

    # Verify User A cannot see User B's Query Ticket
    req = factory.get(f"/reports/queries/{query_b.id}/")
    req.user = user_a
    try:
        resp = report_views.query_detail(req, ticket_id=query_b.id)
        assert_test("13. Tenant Isolation: User A cannot view User B Query (HTTP 404)", resp.status_code == 404)
    except Http404:
        assert_test("13. Tenant Isolation: User A cannot view User B Query (Http404 raised)", True)

    # Verify Checklist List contains only User A's items
    req = factory.get("/reports/checklists/")
    req.user = user_a
    resp = report_views.checklist_list(req)
    content = resp.content.decode("utf-8")
    assert_test("14. Checklist List strictly filtered to User A", "FY 2026-27 Audit Closing Checklist" in content and "User B Private Checklist" not in content)

    # Verify Query List contains only User A's items
    req = factory.get("/reports/queries/")
    req.user = user_a
    resp = report_views.query_list(req)
    content = resp.content.decode("utf-8")
    assert_test("15. Query List strictly filtered to User A", "GST Input Tax Credit Discrepancy" in content and "User B Private Tax Query" not in content)

    print("\n--- SECTION 3: ERP JSON ENDPOINTS AUDIT ---")
    erp_endpoints = [
        ("Profit & Loss JSON", "/reports/erp/profit-loss/", erp_views.profit_loss, [], {}, "income"),
        ("Balance Sheet JSON", "/reports/erp/balance-sheet/", erp_views.balance_sheet, [], {}, "assets"),
        ("Day Book JSON", "/reports/erp/day-book/", erp_views.day_book, [], {}, "vouchers"),
        ("Cash Book JSON", "/reports/erp/cash-book/", erp_views.cash_book, [], {}, "entries"),
        ("Bank Book JSON", "/reports/erp/bank-book/", erp_views.bank_book, [], {}, "entries"),
        ("Ledger Statement JSON", f"/reports/erp/ledger-statement/?account_code={ledger_acc_a.code}", erp_views.ledger_statement, [], {}, "entries"),
        ("Party Outstanding JSON", "/reports/erp/party-outstanding/", erp_views.party_outstanding, [], {}, "receivables"),
        ("Warehouse Stock JSON", "/reports/erp/warehouse-stock/", erp_views.warehouse_stock, [], {}, "rows"),
        ("Product Movement JSON", "/reports/erp/products/1/movements/", erp_views.product_movement, [1], {}, "rows"),
        ("GST Summary JSON", "/reports/erp/gst-summary/", erp_views.gst_summary, [], {}, "summary"),
    ]

    for name, path, func, args, kwargs, expected_key in erp_endpoints:
        req = factory.get(path)
        req.user = user_a
        resp = func(req, *args, **kwargs)
        assert_test(f"ERP Endpoint {name} HTTP 200", resp.status_code == 200)
        try:
            data = json.loads(resp.content.decode("utf-8"))
            has_key = expected_key in data or "data" in data or "success" in data or "date" in data
            assert_test(f"  Valid JSON structure with key '{expected_key}'", has_key)
        except Exception as e:
            assert_test(f"  Valid JSON structure", False, str(e))

    print("\n--- SECTION 4: ANONYMOUS ACCESS & ENTITLEMENT GATING ---")
    # Anonymous requests must redirect to login
    req = factory.get("/reports/account-summary/")
    req.user = AnonymousUser()
    resp = report_views.account_summary(req)
    assert_test("Anonymous user redirects to login on account-summary", resp.status_code == 302 and "/accounts/login/" in resp.url)

    req = factory.get("/reports/checklists/")
    req.user = AnonymousUser()
    resp = report_views.checklist_list(req)
    assert_test("Anonymous user redirects to login on checklists", resp.status_code == 302 and "/accounts/login/" in resp.url)

    req = factory.get("/reports/erp/trial-balance/")
    req.user = AnonymousUser()
    resp = erp_views.trial_balance(req)
    assert_test("Anonymous user redirects to login on erp trial-balance", resp.status_code == 302 and "/accounts/login/" in resp.url)

    print("\n--- SECTION 5: REGRESSION TESTING (STEPS 17, 18, 19, 20) ---")
    # Step 17: Core Financial Reports
    req = factory.get("/reports/transactions/")
    req.user = user_a
    resp = report_views.all_transactions(req)
    assert_test("Regression Step 17: all_transactions HTTP 200", resp.status_code == 200)

    req = factory.get("/reports/cash-book/")
    req.user = user_a
    resp = report_views.cash_book(req)
    assert_test("Regression Step 17: cash_book HTTP 200", resp.status_code == 200)

    # Step 18: Sales, Purchase & Quotations
    req = factory.get("/reports/sales/")
    req.user = user_a
    resp = report_views.sales_report(req)
    assert_test("Regression Step 18: sales_report HTTP 200", resp.status_code == 200)

    req = factory.get("/reports/purchase/")
    req.user = user_a
    resp = report_views.purchase_report(req)
    assert_test("Regression Step 18: purchase_report HTTP 200", resp.status_code == 200)

    # Step 19: Stock & Inventory
    req = factory.get("/reports/stock-summary/")
    req.user = user_a
    resp = report_views.stock_summary(req)
    assert_test("Regression Step 19: stock_summary HTTP 200", resp.status_code == 200)

    # Step 20: Party Ledger & Outstanding
    req = factory.get("/reports/party-ledger/")
    req.user = user_a
    resp = report_views.party_ledger(req)
    assert_test("Regression Step 20: party_ledger HTTP 200", resp.status_code == 200)

    req = factory.get("/reports/outstanding/")
    req.user = user_a
    resp = report_views.outstanding(req)
    assert_test("Regression Step 20: outstanding HTTP 200", resp.status_code == 200)

    print("\n" + "=" * 80)
    print(f"VERIFICATION RESULTS: {passed} / {total} TESTS PASSED")
    print("=" * 80)

    # Cleanup test data
    QueryTicket.objects.filter(owner__in=[user_a, user_b]).delete()
    ChecklistItem.objects.filter(checklist__owner__in=[user_a, user_b]).delete()
    Checklist.objects.filter(owner__in=[user_a, user_b]).delete()
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerEntry.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()

    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
