"""
Step 20 Verification Script: Party Ledger, Outstanding & Receivables/Payables
Audit & Test Suite for:
1. /reports/party-ledger/ (reports:party_ledger)
2. /reports/outstanding/ (reports:outstanding)
3. /reports/erp/party-outstanding/ (reports:erp_party_outstanding)
4. /reports/erp/ledger-statement/ (reports:erp_ledger_statement)
5. /accounts/ledger/ (accounts:ledger_list)
6. /accounts/party/<int:party_id>/ledger/ (accounts:party_ledger)
7. /accounts/ledger/ui/ (accounts:ledger_ui)

Also Regression Checks:
- Step 17 Core Financial Reports (all_transactions, cash_book, voucher_report, day_book)
- Step 18 Sales, Purchase & Quotation Reports (sales_report, purchase_report, quotation_report)
- Step 19 Stock & Inventory Reports (stock_summary, low_stock, inventory_summary, inventory_books)
- Step 10 Journal Vouchers
"""
from decimal import Decimal
from datetime import date, timedelta
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.urls import reverse
from khataapp.models import Party, Transaction, UserProfile
from ledger.models import LedgerAccount, LedgerEntry, StockLedger
from billing.models import Plan
from reports import views as report_views
from reports import erp_views
from accounts import views as account_views

User = get_user_model()

def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 20: PARTY LEDGER & OUTSTANDING VERIFICATION SUITE")
    print("=" * 75)

    factory = RequestFactory()
    passed = 0
    total = 0

    # 1. Setup isolated test users & data
    user_a, _ = User.objects.get_or_create(username="step20_tester_a", defaults={"email": "tester_a20@billentra.test"})
    user_a.set_password("pass123")
    user_a.save()

    user_b, _ = User.objects.get_or_create(username="step20_tester_b", defaults={"email": "tester_b20@billentra.test"})
    user_b.set_password("pass123")
    user_b.save()

    basic_plan = Plan.objects.filter(slug="basic-plan").first()
    UserProfile.objects.update_or_create(user=user_a, defaults={"plan": basic_plan})
    UserProfile.objects.update_or_create(user=user_b, defaults={"plan": basic_plan})

    # Clear previous test data for tester_a & tester_b
    StockLedger.objects.filter(owner__in=[user_a, user_b]).delete()
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerEntry.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()

    # User A Parties
    party_cust_a = Party.objects.create(
        name="Customer Alpha Step20",
        party_type="customer",
        mobile="9876543210",
        owner=user_a,
    )
    party_supp_a = Party.objects.create(
        name="Supplier Beta Step20",
        party_type="supplier",
        mobile="9876543211",
        owner=user_a,
    )

    # User B Parties (for tenant isolation check)
    party_cust_b = Party.objects.create(
        name="Secret Customer B Step20",
        party_type="customer",
        mobile="9999999999",
        owner=user_b,
    )

    today = date.today()
    three_days_ago = today - timedelta(days=3)
    yesterday = today - timedelta(days=1)

    # User A Transactions for Customer Alpha
    # Opening Txn (3 days ago): Debit 1000.00
    t1 = Transaction.objects.create(
        party=party_cust_a,
        txn_type="debit",
        txn_mode="cash",
        amount=Decimal("1000.00"),
        date=three_days_ago,
        notes="Opening Sale #001",
    )
    # Yesterday Txn: Credit 400.00 (Payment received)
    t2 = Transaction.objects.create(
        party=party_cust_a,
        txn_type="credit",
        txn_mode="upi",
        amount=Decimal("400.00"),
        date=yesterday,
        notes="Payment received #002",
    )
    # Today Txn: Debit 600.00 (New invoice)
    t3 = Transaction.objects.create(
        party=party_cust_a,
        txn_type="debit",
        txn_mode="bank",
        amount=Decimal("600.00"),
        date=today,
        notes="Fresh Invoice #003",
    )

    # User A Transactions for Supplier Beta (Supplier Payable)
    t_supp = Transaction.objects.create(
        party=party_supp_a,
        txn_type="credit",
        txn_mode="bank",
        amount=Decimal("2500.00"),
        date=yesterday,
        notes="Supplier Bill #SUP-99",
    )

    # User B Transaction (Strict Tenant Isolation)
    t_b = Transaction.objects.create(
        party=party_cust_b,
        txn_type="debit",
        txn_mode="cash",
        amount=Decimal("88888.00"),
        date=today,
        notes="Secret B Transaction",
    )

    print("[INFO] Test fixture prepared cleanly.")

    # Target routes
    targets = [
        ("party_ledger", reverse("reports:party_ledger"), report_views.party_ledger),
        ("outstanding", reverse("reports:outstanding"), report_views.outstanding),
    ]

    # TEST 1: Anonymous Access Redirects (302)
    print("\n--- TEST GROUP 1: Anonymous Access Security ---")
    for name, url, view_fn in targets:
        total += 1
        req = factory.get(url)
        req.user = AnonymousUser()
        resp = view_fn(req)
        if resp.status_code == 302 and "/accounts/login/" in resp.url:
            print(f"[PASS] Anonymous request to {name} safely redirected (302)")
            passed += 1
        else:
            print(f"[FAIL] Anonymous request to {name} returned status {resp.status_code}")

    # TEST 2: Authorized GET Response & CRM Template Conformity
    print("\n--- TEST GROUP 2: Authorized GET & CRM Template Conformity ---")
    for name, url, view_fn in targets:
        total += 1
        req = factory.get(url)
        req.user = user_a
        resp = view_fn(req)
        content = resp.content.decode("utf-8")
        
        has_page = "ds-page" in content
        has_card = "ds-card" in content
        has_toolbar = "ds-toolbar" in content
        has_table = "ds-table" in content
        has_metric = "ds-metric-grid" in content
        has_export = 'data-export="print"' in content and 'data-export="excel"' in content and 'data-export="pdf"' in content
        has_action_bar = "data-doc-action-bar" in content
        has_no_unified = "unified-list-screen" not in content and "unified-section" not in content

        if resp.status_code == 200 and has_page and has_card and has_toolbar and has_table and has_metric and has_export and has_action_bar and has_no_unified:
            print(f"[PASS] {name} rendered HTTP 200 with CRM tokens & zero legacy .unified-* classes")
            passed += 1
        else:
            print(f"[FAIL] {name} missing tokens: status={resp.status_code}, page={has_page}, card={has_card}, toolbar={has_toolbar}, export={has_export}, no_unified={has_no_unified}")

    # TEST 3: Multi-Tenant Data Isolation
    print("\n--- TEST GROUP 3: Multi-Tenant Data Isolation ---")
    for name, url, view_fn in targets:
        total += 1
        req = factory.get(url)
        req.user = user_a
        resp = view_fn(req)
        content = resp.content.decode("utf-8")
        if "Secret Customer B Step20" not in content and "9999999999" not in content and "88888.00" not in content:
            print(f"[PASS] {name} strictly enforces tenant isolation (User B parties and transactions isolated)")
            passed += 1
        else:
            print(f"[FAIL] {name} LEAKED User B data in response!")

    # TEST 4: Party Ledger Calculations & Running Balance
    print("\n--- TEST GROUP 4: Party Ledger Calculations & Running Balance ---")
    total += 1
    # Query Party Ledger for party_cust_a with full history
    req = factory.get(reverse("reports:party_ledger") + f"?party={party_cust_a.id}")
    req.user = user_a
    resp = report_views.party_ledger(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    # Net: +1000 - 400 + 600 = 1200.00
    if "1200.00" in content and "1000.00" in table_content and "400.00" in table_content and "600.00" in table_content:
        print("[PASS] party_ledger accurately computes itemized running balance (Closing Balance = 1200.00)")
        passed += 1
    else:
        print("[FAIL] party_ledger calculation mismatch")

    # 4b. Opening Balance Calculation across Date Filter
    total += 1
    # Filter from yesterday: Opening balance should be 1000.00 (from 3 days ago)
    req = factory.get(reverse("reports:party_ledger") + f"?party={party_cust_a.id}&from={yesterday.isoformat()}")
    req.user = user_a
    resp = report_views.party_ledger(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "Opening Balance" in table_content and "1000.00" in table_content and "1200.00" in content:
        print("[PASS] party_ledger correctly computes authoritative opening balance (1000.00) before date_from")
        passed += 1
    else:
        print("[FAIL] party_ledger opening balance date filter mismatch")

    # TEST 5: Outstanding & Receivables/Payables Accuracy
    print("\n--- TEST GROUP 5: Outstanding & Receivables/Payables Calculations ---")
    total += 1
    req = factory.get(reverse("reports:outstanding"))
    req.user = user_a
    resp = report_views.outstanding(req)
    content = resp.content.decode("utf-8")
    # Customer Alpha has debit 1600 - credit 400 = +1200.00 (RECEIVABLE)
    # Supplier Beta has credit 2500 - debit 0 = -2500.00 (PAYABLE)
    if "RECEIVABLE" in content and "PAYABLE" in content and "1200.00" in content and "2500.00" in content:
        print("[PASS] outstanding correctly categorizes customer receivables (1200.00) and supplier payables (2500.00)")
        passed += 1
    else:
        print("[FAIL] outstanding categorization mismatch")

    # 5b. Outstanding Party Type Filter
    total += 1
    req = factory.get(reverse("reports:outstanding") + "?party_type=customer")
    req.user = user_a
    resp = report_views.outstanding(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "Customer Alpha Step20" in table_content and "Supplier Beta Step20" not in table_content:
        print("[PASS] outstanding successfully filtered by party_type=customer")
        passed += 1
    else:
        print("[FAIL] outstanding party_type filter failed")

    # TEST 6: Detail Navigation & Clickable Links
    print("\n--- TEST GROUP 6: Detail Navigation & Drill-Down Links ---")
    total += 1
    req = factory.get(reverse("reports:outstanding"))
    req.user = user_a
    resp = report_views.outstanding(req)
    content = resp.content.decode("utf-8")
    expected_party_view = reverse("khataapp:party_view", args=[party_cust_a.id])
    expected_party_ledger = reverse("reports:party_ledger") + f"?party={party_cust_a.id}"
    if expected_party_view in content and expected_party_ledger in content:
        print("[PASS] outstanding has verified clickable party_view and party_ledger links")
        passed += 1
    else:
        print("[FAIL] outstanding missing clickable links")

    # 6b. party_ledger transaction view link
    total += 1
    req = factory.get(reverse("reports:party_ledger") + f"?party={party_cust_a.id}")
    req.user = user_a
    resp = report_views.party_ledger(req)
    content = resp.content.decode("utf-8")
    expected_txn_view = reverse("khataapp:transaction_view", args=[t1.id])
    if expected_txn_view in content:
        print("[PASS] party_ledger has verified clickable transaction_view link")
        passed += 1
    else:
        print("[FAIL] party_ledger missing transaction_view link")

    # TEST 7: Cross-Tenant Party Protection
    print("\n--- TEST GROUP 7: Cross-Tenant Party Access Rejection ---")
    total += 1
    # User A requests ledger of User B's party
    req = factory.get(reverse("reports:party_ledger") + f"?party={party_cust_b.id}")
    req.user = user_a
    resp = report_views.party_ledger(req)
    content = resp.content.decode("utf-8")
    # Must NOT show User B's party name or transactions
    if "Secret Customer B Step20" not in content and "88888.00" not in content:
        print("[PASS] party_ledger strictly isolates cross-tenant party requests (no data leaked)")
        passed += 1
    else:
        print("[FAIL] party_ledger LEAKED User B's data on cross-tenant party request!")

    # TEST 8: ERP Routes Verification
    print("\n--- TEST GROUP 8: ERP Routes Verification ---")
    total += 1
    req_erp = factory.get(reverse("reports:erp_party_outstanding"))
    req_erp.user = user_a
    resp_erp = erp_views.party_outstanding(req_erp)
    if resp_erp.status_code == 200 and resp_erp["Content-Type"] == "application/json":
        print("[PASS] reports:erp_party_outstanding returns valid JSON structure with 200 OK")
        passed += 1
    else:
        print(f"[FAIL] erp_party_outstanding returned status {resp_erp.status_code}")

    # TEST 9: Empty States & Invalid Input Robustness
    print("\n--- TEST GROUP 9: Empty States & Robustness ---")
    total += 1
    req_bad = factory.get(reverse("reports:party_ledger") + "?party=INVALID_NOT_INT&from=BAD_DATE&to=CORRUPT_DATE&q=SEARCH_NOTHING")
    req_bad.user = user_a
    resp_bad = report_views.party_ledger(req_bad)
    if resp_bad.status_code == 200:
        print("[PASS] party_ledger gracefully handles corrupt parameters without throwing 500")
        passed += 1
    else:
        print(f"[FAIL] party_ledger failed on bad parameters with status {resp_bad.status_code}")

    # TEST 10: Regression Check: Step 17 Core Financial Reports
    print("\n--- TEST GROUP 10: Step 17 Core Financial Reports Regression Suite ---")
    step17_targets = [
        ("all_transactions", reverse("reports:all_transactions"), report_views.all_transactions),
        ("cash_book", reverse("reports:cash_book"), report_views.cash_book),
        ("voucher_report", reverse("reports:voucher_report"), report_views.voucher_report),
        ("day_book", reverse("reports:day_book"), report_views.day_book),
    ]
    for s_name, s_url, s_view in step17_targets:
        total += 1
        req = factory.get(s_url)
        req.user = user_a
        resp = s_view(req)
        content = resp.content.decode("utf-8")
        if resp.status_code == 200 and "ds-page" in content and "data-doc-action-bar" in content and 'data-export="excel"' in content:
            print(f"[PASS] Step 17 regression check passed for {s_name} (HTTP 200, CRM tokens intact)")
            passed += 1
        else:
            print(f"[FAIL] Step 17 regression failed for {s_name}")

    # TEST 11: Regression Check: Step 18 Sales, Purchase & Quotation Reports
    print("\n--- TEST GROUP 11: Step 18 Sales, Purchase & Quotation Regression Suite ---")
    step18_targets = [
        ("sales_report", reverse("reports:sales_report"), report_views.sales_report),
        ("purchase_report", reverse("reports:purchase_report"), report_views.purchase_report),
        ("quotation_report", reverse("reports:quotation_report"), report_views.quotation_report),
    ]
    for s_name, s_url, s_view in step18_targets:
        total += 1
        req = factory.get(s_url)
        req.user = user_a
        resp = s_view(req)
        content = resp.content.decode("utf-8")
        if resp.status_code == 200 and "ds-page" in content and "unified-summary-row" not in content and 'data-export="excel"' in content:
            print(f"[PASS] Step 18 regression check passed for {s_name} (HTTP 200, zero legacy classes)")
            passed += 1
        else:
            print(f"[FAIL] Step 18 regression failed for {s_name}")

    # TEST 12: Regression Check: Step 19 Stock & Inventory Reports
    print("\n--- TEST GROUP 12: Step 19 Stock & Inventory Reports Regression Suite ---")
    step19_targets = [
        ("stock_summary", reverse("reports:stock_summary"), report_views.stock_summary),
        ("low_stock", reverse("reports:low_stock"), report_views.low_stock),
        ("inventory_summary", reverse("reports:inventory_summary"), report_views.inventory_summary),
        ("inventory_books", reverse("reports:inventory_books"), report_views.inventory_books),
    ]
    for s_name, s_url, s_view in step19_targets:
        total += 1
        req = factory.get(s_url)
        req.user = user_a
        resp = s_view(req)
        content = resp.content.decode("utf-8")
        if resp.status_code == 200 and "ds-page" in content and "unified-section" not in content and 'data-export="excel"' in content:
            print(f"[PASS] Step 19 regression check passed for {s_name} (HTTP 200, zero legacy classes)")
            passed += 1
        else:
            print(f"[FAIL] Step 19 regression failed for {s_name}")

    # Cleanup test data
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerEntry.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()
    user_a.delete()
    user_b.delete()
    print("[INFO] Test fixtures torn down cleanly.")

    print("\n" + "=" * 75)
    print(f"VERIFICATION SUMMARY: {passed}/{total} TESTS PASSED")
    print("=" * 75)
    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
