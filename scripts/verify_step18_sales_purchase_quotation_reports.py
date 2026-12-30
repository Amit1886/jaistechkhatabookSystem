"""
Step 18 Verification Script: Sales, Purchase & Quotation Reports Smart UI
Audit & Test Suite for:
1. /reports/sales/ (reports:sales_report)
2. /reports/purchase/ (reports:purchase_report)
3. /reports/quotations/ (reports:quotation_report)
Also Regression Checks Step 17 Core Financial Reports:
- all_transactions, cash_book, voucher_report, day_book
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
from ledger.models import LedgerAccount
from khataapp.models import Party, Transaction
from commerce.models import Quotation
from reports import views as report_views

User = get_user_model()

def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 18: SALES, PURCHASE & QUOTATION REPORTS VERIFICATION SUITE")
    print("=" * 75)

    factory = RequestFactory()
    passed = 0
    total = 0

    # 1. Setup isolated test users & data
    user_a, _ = User.objects.get_or_create(username="step18_tester_a", defaults={"email": "tester_a18@billentra.test"})
    user_a.set_password("pass123")
    user_a.save()

    user_b, _ = User.objects.get_or_create(username="step18_tester_b", defaults={"email": "tester_b18@billentra.test"})
    user_b.set_password("pass123")
    user_b.save()

    # Clear previous test data for tester_a & tester_b
    Quotation.objects.filter(party__owner__in=[user_a, user_b]).delete()
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()

    cust_a = Party.objects.create(name="Customer Step18", party_type="customer", owner=user_a)
    supp_a = Party.objects.create(name="Supplier Step18", party_type="supplier", owner=user_a)
    cust_b = Party.objects.create(name="Customer Secret B", party_type="customer", owner=user_b)

    today = date.today()
    yesterday = today - timedelta(days=1)

    # User A Sales & Purchases (Transaction entries)
    # Sales: txn_type="credit"
    sale1 = Transaction.objects.create(party=cust_a, txn_type="credit", txn_mode="cash", amount=Decimal("12500.00"), date=today, notes="Main Invoice Sale")
    sale2 = Transaction.objects.create(party=cust_a, txn_type="credit", txn_mode="upi", amount=Decimal("7500.00"), date=yesterday, notes="Secondary Sale")
    # Purchases: txn_type="debit"
    pur1 = Transaction.objects.create(party=supp_a, txn_type="debit", txn_mode="bank", amount=Decimal("5000.00"), date=today, notes="Raw Materials Purchase")
    pur2 = Transaction.objects.create(party=supp_a, txn_type="debit", txn_mode="cash", amount=Decimal("2000.00"), date=yesterday, notes="Office Supplies")

    # User A Quotations
    q1 = Quotation.objects.create(
        quotation_number="QT-2026-001",
        party=cust_a,
        date=today,
        valid_till=today + timedelta(days=15),
        status=Quotation.Status.SENT,
        total_amount=Decimal("45000.00"),
        remarks="Enterprise CRM deployment quote",
    )
    q2 = Quotation.objects.create(
        quotation_number="QT-2026-002",
        party=cust_a,
        date=yesterday,
        valid_till=yesterday + timedelta(days=10),
        status=Quotation.Status.DRAFT,
        total_amount=Decimal("15000.00"),
        remarks="Standard support quote",
    )

    # User B data for Tenant Isolation
    tb = Transaction.objects.create(party=cust_b, txn_type="credit", txn_mode="cash", amount=Decimal("88888.00"), date=today, notes="Secret B Sale")
    qb = Quotation.objects.create(
        quotation_number="QT-SECRET-B",
        party=cust_b,
        date=today,
        status=Quotation.Status.APPROVED,
        total_amount=Decimal("99999.00"),
        remarks="Confidential quote B",
    )

    print("[INFO] Test fixture prepared cleanly.")

    # Target views map
    targets = [
        ("sales_report", reverse("reports:sales_report"), report_views.sales_report),
        ("purchase_report", reverse("reports:purchase_report"), report_views.purchase_report),
        ("quotation_report", reverse("reports:quotation_report"), report_views.quotation_report),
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
        has_no_unified = "unified-summary-row" not in content

        if resp.status_code == 200 and has_page and has_card and has_toolbar and has_table and has_metric and has_export and has_action_bar and has_no_unified:
            print(f"[PASS] {name} rendered HTTP 200 with CRM tokens & zero legacy .unified-summary-row classes")
            passed += 1
        else:
            print(f"[FAIL] {name} missing tokens: status={resp.status_code}, page={has_page}, card={has_card}, unified_removed={has_no_unified}")

    # TEST 3: Multi-Tenant Data Isolation
    print("\n--- TEST GROUP 3: Multi-Tenant Data Isolation ---")
    for name, url, view_fn in targets:
        total += 1
        req = factory.get(url)
        req.user = user_a
        resp = view_fn(req)
        content = resp.content.decode("utf-8")
        if "Customer Secret B" not in content and "88888.00" not in content and "QT-SECRET-B" not in content and "99999.00" not in content:
            print(f"[PASS] {name} strictly isolates tenant data (User B data completely excluded)")
            passed += 1
        else:
            print(f"[FAIL] {name} LEAKED User B data in response!")

    # TEST 4: Date Range, Party & Field Filters
    print("\n--- TEST GROUP 4: Server-Side Date & Field Filtering ---")

    # 4a. sales_report filtering
    total += 1
    req = factory.get(reverse("reports:sales_report") + "?mode=cash")
    req.user = user_a
    resp = report_views.sales_report(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    # Should include sale1 (12500, cash), exclude sale2 (7500, upi)
    if "12500.00" in table_content and "7500.00" not in table_content and "12500.00" in content:
        print("[PASS] sales_report correctly filtered by mode=cash (Total=12500.00)")
        passed += 1
    else:
        print("[FAIL] sales_report mode filter mismatch in table or total")

    # 4b. purchase_report filtering
    total += 1
    req = factory.get(reverse("reports:purchase_report") + f"?from={today.strftime('%Y-%m-%d')}&to={today.strftime('%Y-%m-%d')}")
    req.user = user_a
    resp = report_views.purchase_report(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    # Should include pur1 (5000, today), exclude pur2 (2000, yesterday)
    if "5000.00" in table_content and "2000.00" not in table_content and "5000.00" in content:
        print("[PASS] purchase_report correctly filtered by date range (Total=5000.00)")
        passed += 1
    else:
        print("[FAIL] purchase_report date filter mismatch in table or total")

    # 4c. quotation_report filtering
    total += 1
    req = factory.get(reverse("reports:quotation_report") + "?status=sent")
    req.user = user_a
    resp = report_views.quotation_report(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    # Should include q1 (QT-2026-001, 45000), exclude q2 (QT-2026-002, 15000)
    if "QT-2026-001" in table_content and "QT-2026-002" not in table_content and "45000.00" in content:
        print("[PASS] quotation_report correctly filtered by status=sent (Total=45000.00)")
        passed += 1
    else:
        print("[FAIL] quotation_report status filter mismatch in table or total")

    # TEST 5: Detail Links & Navigation Integrity
    print("\n--- TEST GROUP 5: Detail Links & Navigation Integrity ---")
    total += 1
    req = factory.get(reverse("reports:sales_report"))
    req.user = user_a
    resp = report_views.sales_report(req)
    content = resp.content.decode("utf-8")
    expected_party_link = reverse("khataapp:party_view", args=[cust_a.id])
    expected_view_link = reverse("khataapp:transaction_view", args=[sale1.id])
    if expected_party_link in content and expected_view_link in content:
        print("[PASS] sales_report has verified clickable party and transaction detail links")
        passed += 1
    else:
        print("[FAIL] sales_report missing expected detail links")

    total += 1
    req = factory.get(reverse("reports:quotation_report"))
    req.user = user_a
    resp = report_views.quotation_report(req)
    content = resp.content.decode("utf-8")
    expected_quote_link = reverse("commerce:quotation_detail", args=[q1.id])
    expected_quote_party = reverse("khataapp:party_view", args=[cust_a.id])
    if expected_quote_link in content and expected_quote_party in content:
        print("[PASS] quotation_report has verified clickable quotation # and party links")
        passed += 1
    else:
        print("[FAIL] quotation_report missing expected detail links")

    # TEST 6: Empty State Verification
    print("\n--- TEST GROUP 6: Empty States for Zero Results ---")
    total += 1
    req = factory.get(reverse("reports:quotation_report") + "?q=NON_EXISTENT_MATCH")
    req.user = user_a
    resp = report_views.quotation_report(req)
    content = resp.content.decode("utf-8")
    if "No quotations found for the selected criteria." in content:
        print("[PASS] quotation_report gracefully renders empty state when zero matches occur")
        passed += 1
    else:
        print("[FAIL] quotation_report missing clean empty state message")

    # TEST 7: Invalid Filter Input Robustness
    print("\n--- TEST GROUP 7: Invalid Input Robustness ---")
    total += 1
    req = factory.get(reverse("reports:sales_report") + "?from=INVALID&to=CORRUPT&party=NOT_A_NUMBER&mode=FAKE_MODE")
    req.user = user_a
    resp = report_views.sales_report(req)
    if resp.status_code == 200:
        print("[PASS] sales_report handles malformed parameters safely without throwing 500")
        passed += 1
    else:
        print(f"[FAIL] sales_report crashed with status {resp.status_code} on invalid input")

    # TEST 8: Step 17 Core Financial Reports Regression Checks
    print("\n--- TEST GROUP 8: Step 17 Core Financial Reports Regression Suite ---")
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
            print(f"[PASS] Step 17 regression check passed for {s_name} (HTTP 200, CRM tokens & exports intact)")
            passed += 1
        else:
            print(f"[FAIL] Step 17 regression failed for {s_name}")

    # Cleanup test data
    Quotation.objects.filter(party__owner__in=[user_a, user_b]).delete()
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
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

