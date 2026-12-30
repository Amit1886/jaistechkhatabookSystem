"""
Step 17 Verification Script: Core Financial Registers & Cash Books Smart UI
Audit & Test Suite for:
1. /reports/transactions/ (reports:all_transactions)
2. /reports/cash-book/ (reports:cash_book)
3. /reports/voucher-report/ (reports:voucher_report)
4. /reports/day-book/ (reports:day_book)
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
from reports import views as report_views

User = get_user_model()

def run_tests():
    print("=" * 70)
    print("BILLENTRA STEP 17: CORE FINANCIAL REPORTS VERIFICATION SUITE")
    print("=" * 70)

    factory = RequestFactory()
    passed = 0
    total = 0

    # 1. Setup isolated test users & data
    user_a, _ = User.objects.get_or_create(username="step17_tester_a", defaults={"email": "tester_a@billentra.test"})
    user_a.set_password("pass123")
    user_a.save()

    user_b, _ = User.objects.get_or_create(username="step17_tester_b", defaults={"email": "tester_b@billentra.test"})
    user_b.set_password("pass123")
    user_b.save()

    # Clear previous test data for tester_a & tester_b
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()

    party_a1 = Party.objects.create(name="Customer Alpha", party_type="customer", owner=user_a)
    party_a2 = Party.objects.create(name="Supplier Beta", party_type="supplier", owner=user_a)
    party_b1 = Party.objects.create(name="Tenant B Secret Party", party_type="customer", owner=user_b)

    today = date.today()
    yesterday = today - timedelta(days=1)

    # User A transactions
    t1 = Transaction.objects.create(party=party_a1, txn_type="credit", txn_mode="cash", amount=Decimal("1500.00"), date=today, notes="Sale receipt")
    t2 = Transaction.objects.create(party=party_a1, txn_type="debit", txn_mode="cash", amount=Decimal("500.00"), date=today, notes="Cash refund")
    t3 = Transaction.objects.create(party=party_a2, txn_type="debit", txn_mode="bank", amount=Decimal("2000.00"), date=yesterday, notes="Supplier payment")
    t4 = Transaction.objects.create(party=party_a2, txn_type="credit", txn_mode="upi", amount=Decimal("3000.00"), date=today, notes="Online receipt")

    # User B transaction (for tenant isolation check)
    tb = Transaction.objects.create(party=party_b1, txn_type="credit", txn_mode="cash", amount=Decimal("9999.00"), date=today, notes="Secret B")

    print("[INFO] Test fixture prepared cleanly.")

    # Target views map
    targets = [
        ("all_transactions", reverse("reports:all_transactions"), report_views.all_transactions),
        ("cash_book", reverse("reports:cash_book"), report_views.cash_book),
        ("voucher_report", reverse("reports:voucher_report"), report_views.voucher_report),
        ("day_book", reverse("reports:day_book"), report_views.day_book),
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

    # TEST 2: Authorized GET Response & Template Validation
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
        has_export = 'data-export="print"' in content and 'data-export="excel"' in content and 'data-export="pdf"' in content
        has_action_bar = "data-doc-action-bar" in content

        if resp.status_code == 200 and has_page and has_card and has_toolbar and has_table and has_export and has_action_bar:
            print(f"[PASS] {name} rendered HTTP 200 with CRM tokens (.ds-page, .ds-card, .ds-toolbar, .ds-table, [data-export], [data-doc-action-bar])")
            passed += 1
        else:
            print(f"[FAIL] {name} missing tokens: status={resp.status_code}, page={has_page}, card={has_card}, toolbar={has_toolbar}, table={has_table}, export={has_export}")

    # TEST 3: Multi-Tenant Isolation (User A must never see User B's party or transaction)
    print("\n--- TEST GROUP 3: Multi-Tenant Data Isolation ---")
    for name, url, view_fn in targets:
        total += 1
        req = factory.get(url)
        req.user = user_a
        resp = view_fn(req)
        content = resp.content.decode("utf-8")
        if "Tenant B Secret Party" not in content and "9999.00" not in content:
            print(f"[PASS] {name} enforces strict tenant isolation (User B data completely isolated)")
            passed += 1
        else:
            print(f"[FAIL] {name} LEAKED User B data in response!")

    # TEST 4: Date Range & Field Filters
    print("\n--- TEST GROUP 4: Server-Side Date & Field Filtering ---")
    
    # 4a. all_transactions filters
    total += 1
    req = factory.get(reverse("reports:all_transactions") + "?type=credit&mode=cash")
    req.user = user_a
    resp = report_views.all_transactions(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "Customer Alpha" in table_content and "1500.00" in table_content and "Cash refund" not in table_content:
        print("[PASS] all_transactions correctly filtered by type=credit and mode=cash")
        passed += 1
    else:
        print("[FAIL] all_transactions filter mismatch in rendered table")

    # 4b. cash_book filters (only cash entries)
    total += 1
    req = factory.get(reverse("reports:cash_book"))
    req.user = user_a
    resp = report_views.cash_book(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "1500.00" in content and "500.00" in content and "1000.00" in content and "Supplier Beta" not in table_content:
        print("[PASS] cash_book correctly aggregates cash-only entries (In=1500, Out=500, Balance=1000)")
        passed += 1
    else:
        print("[FAIL] cash_book aggregation error in rendered content")

    # 4c. voucher_report search query
    total += 1
    req = factory.get(reverse("reports:voucher_report") + "?q=Online+receipt")
    req.user = user_a
    resp = report_views.voucher_report(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "Online receipt" in table_content and "3000.00" in table_content and "Sale receipt" not in table_content:
        print("[PASS] voucher_report search query correctly matched note 'Online receipt'")
        passed += 1
    else:
        print("[FAIL] voucher_report query filter error in rendered table")

    # 4d. day_book date filtering
    total += 1
    req = factory.get(reverse("reports:day_book") + f"?date={yesterday.strftime('%Y-%m-%d')}")
    req.user = user_a
    resp = report_views.day_book(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "Supplier Beta" in table_content and "2000.00" in table_content and "Customer Alpha" not in table_content:
        print(f"[PASS] day_book correctly filtered by selected date {yesterday} (Supplier Beta, 2000.00 in table)")
        passed += 1
    else:
        print("[FAIL] day_book date filtering error in rendered table")

    # TEST 5: Detail Links Verification
    print("\n--- TEST GROUP 5: Detail Links & Navigation Integrity ---")
    total += 1
    req = factory.get(reverse("reports:all_transactions"))
    req.user = user_a
    resp = report_views.all_transactions(req)
    content = resp.content.decode("utf-8")
    expected_party_link = reverse("khataapp:party_view", args=[party_a1.id])
    expected_view_link = reverse("khataapp:transaction_view", args=[t1.id])
    expected_edit_link = reverse("khataapp:transaction_edit", args=[t1.id])

    if expected_party_link in content and expected_view_link in content and expected_edit_link in content:
        print("[PASS] all_transactions has verified clickable party and transaction detail/edit links")
        passed += 1
    else:
        print(f"[FAIL] all_transactions missing expected detail links: party={expected_party_link in content}, view={expected_view_link in content}")

    total += 1
    req = factory.get(reverse("reports:voucher_report"))
    req.user = user_a
    resp = report_views.voucher_report(req)
    content = resp.content.decode("utf-8")
    expected_voucher_view = reverse("khataapp:transaction_view", args=[t4.id])
    if expected_voucher_view in content:
        print(f"[PASS] voucher_report has verified clickable voucher detail link #{t4.id}")
        passed += 1
    else:
        print(f"[FAIL] voucher_report missing voucher link: {expected_voucher_view in content}")

    # TEST 6: Empty State Verification
    print("\n--- TEST GROUP 6: Empty States for Zero Results ---")
    total += 1
    future_date = (today + timedelta(days=365)).strftime("%Y-%m-%d")
    req = factory.get(reverse("reports:day_book") + f"?date={future_date}")
    req.user = user_a
    resp = report_views.day_book(req)
    content = resp.content.decode("utf-8")
    if "No transactions recorded for" in content:
        print("[PASS] day_book gracefully presents empty state when no transactions exist")
        passed += 1
    else:
        print("[FAIL] day_book missing clean empty state message")

    # TEST 7: Invalid Filter Input Handling
    print("\n--- TEST GROUP 7: Invalid Input Robustness ---")
    total += 1
    req = factory.get(reverse("reports:all_transactions") + "?from=INVALID_DATE&to=CORRUPT_DATA&party=NOT_AN_ID")
    req.user = user_a
    resp = report_views.all_transactions(req)
    if resp.status_code == 200:
        print("[PASS] all_transactions handles malformed date/party parameters safely without throwing 500")
        passed += 1
    else:
        print(f"[FAIL] all_transactions crashed with status {resp.status_code} on invalid input")

    # Cleanup test data
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()
    user_a.delete()
    user_b.delete()
    print("[INFO] Test fixtures torn down cleanly.")

    print("\n" + "=" * 70)
    print(f"VERIFICATION SUMMARY: {passed}/{total} TESTS PASSED")
    print("=" * 70)
    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
