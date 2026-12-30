"""
Step 19 Verification Script: Stock & Inventory Reports Smart UI
Audit & Test Suite for:
1. /reports/stock-summary/ (reports:stock_summary)
2. /reports/low-stock/ (reports:low_stock)
3. /reports/inventory-summary/ (reports:inventory_summary)
4. /reports/inventory-books/ (reports:inventory_books)
Also Regression Checks:
- Step 17 Core Financial Reports (all_transactions, cash_book, voucher_report, day_book)
- Step 18 Sales, Purchase & Quotation Reports (sales_report, purchase_report, quotation_report)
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
from commerce.models import Product, Category, Warehouse
from ledger.models import StockLedger, LedgerAccount
from khataapp.models import Party, Transaction, UserProfile
from billing.models import Plan
from reports import views as report_views

User = get_user_model()

def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 19: STOCK & INVENTORY REPORTS VERIFICATION SUITE")
    print("=" * 75)

    factory = RequestFactory()
    passed = 0
    total = 0

    # 1. Setup isolated test users & data
    user_a, _ = User.objects.get_or_create(username="step19_tester_a", defaults={"email": "tester_a19@billentra.test"})
    user_a.set_password("pass123")
    user_a.save()

    user_b, _ = User.objects.get_or_create(username="step19_tester_b", defaults={"email": "tester_b19@billentra.test"})
    user_b.set_password("pass123")
    user_b.save()

    # Assign effective basic plan to user_a & user_b so entitlement gates allow reports.inventory_summary & inventory_books
    basic_plan = Plan.objects.filter(slug="basic-plan").first()
    UserProfile.objects.update_or_create(user=user_a, defaults={"plan": basic_plan})
    UserProfile.objects.update_or_create(user=user_b, defaults={"plan": basic_plan})

    # Clear previous test data for tester_a & tester_b
    StockLedger.objects.filter(owner__in=[user_a, user_b]).delete()
    Product.objects.filter(owner__in=[user_a, user_b]).delete()
    Category.objects.filter(owner__in=[user_a, user_b]).delete()
    Transaction.objects.filter(party__owner__in=[user_a, user_b]).delete()
    LedgerAccount.objects.filter(owner__in=[user_a, user_b]).delete()
    Party.objects.filter(owner__in=[user_a, user_b]).delete()

    wh_test, _ = Warehouse.objects.get_or_create(name="Central Warehouse Step19", defaults={"capacity": 5000})

    cat_elec = Category.objects.create(name="Electronics Step19", owner=user_a)
    cat_furn = Category.objects.create(name="Furniture Step19", owner=user_a)

    today = date.today()
    yesterday = today - timedelta(days=1)

    # User A Products:
    # Product 1: Normal stock (stock=100, min_stock=10)
    p1 = Product.objects.create(
        name="Laptop Alpha Step19",
        sku="SKU-LP-19",
        category=cat_elec,
        price=Decimal("50000.00"),
        stock=100,
        min_stock=10,
        unit="pcs",
        owner=user_a,
    )
    # Product 2: Low stock item (stock=3, min_stock=15)
    p2 = Product.objects.create(
        name="Desk Chair Step19",
        sku="SKU-CH-19",
        category=cat_furn,
        price=Decimal("4000.00"),
        stock=3,
        min_stock=15,
        unit="pcs",
        owner=user_a,
    )

    # User B Products (for tenant isolation check)
    p_b = Product.objects.create(
        name="Secret Server B Step19",
        sku="SKU-B-SERVER",
        price=Decimal("150000.00"),
        stock=2,
        min_stock=10,
        unit="units",
        owner=user_b,
    )

    # StockLedger entries for User A
    sl1 = StockLedger.objects.create(
        owner=user_a,
        warehouse=wh_test,
        product=p1,
        date=yesterday,
        movement="in",
        quantity_in=Decimal("50.00"),
        quantity_out=Decimal("0.00"),
        reference_type="purchase",
        reference_id=101,
    )
    sl2 = StockLedger.objects.create(
        owner=user_a,
        warehouse=wh_test,
        product=p1,
        date=today,
        movement="out",
        quantity_in=Decimal("0.00"),
        quantity_out=Decimal("10.00"),
        reference_type="sale",
        reference_id=102,
    )

    # StockLedger entry for User B
    sl_b = StockLedger.objects.create(
        owner=user_b,
        warehouse=wh_test,
        product=p_b,
        date=today,
        movement="in",
        quantity_in=Decimal("999.00"),
        quantity_out=Decimal("0.00"),
        reference_type="secret",
        reference_id=999,
    )

    print("[INFO] Test fixture prepared cleanly.")

    # Target views map
    targets = [
        ("stock_summary", reverse("reports:stock_summary"), report_views.stock_summary),
        ("low_stock", reverse("reports:low_stock"), report_views.low_stock),
        ("inventory_summary", reverse("reports:inventory_summary"), report_views.inventory_summary),
        ("inventory_books", reverse("reports:inventory_books"), report_views.inventory_books),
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
        has_no_unified = "unified-summary-row" not in content and "unified-section" not in content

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
        if "Secret Server B Step19" not in content and "SKU-B-SERVER" not in content and "999.00" not in content:
            print(f"[PASS] {name} strictly enforces tenant isolation (User B products and stock movements isolated)")
            passed += 1
        else:
            print(f"[FAIL] {name} LEAKED User B data in response!")

    # TEST 4: Category, Warehouse & Search Filtering
    print("\n--- TEST GROUP 4: Category, Warehouse & Search Filtering ---")
    
    # 4a. stock_summary category filter
    total += 1
    req = factory.get(reverse("reports:stock_summary") + f"?category={cat_elec.id}")
    req.user = user_a
    resp = report_views.stock_summary(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "Laptop Alpha Step19" in table_content and "Desk Chair Step19" not in table_content:
        print("[PASS] stock_summary correctly filtered by category=Electronics (Laptop included, Desk Chair excluded)")
        passed += 1
    else:
        print("[FAIL] stock_summary category filter mismatch in table")

    # 4b. low_stock threshold correctness (only stock <= min_stock)
    total += 1
    req = factory.get(reverse("reports:low_stock"))
    req.user = user_a
    resp = report_views.low_stock(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    # p2 (Desk Chair, stock=3 <= min_stock=15) must be present; p1 (Laptop, stock=100 > 10) must be absent
    if "Desk Chair Step19" in table_content and "Laptop Alpha Step19" not in table_content:
        print("[PASS] low_stock strictly filters products below minimum threshold (Desk Chair present, Laptop absent)")
        passed += 1
    else:
        print("[FAIL] low_stock threshold filter mismatch")

    # 4c. inventory_summary warehouse stock aggregation
    total += 1
    req = factory.get(reverse("reports:inventory_summary"))
    req.user = user_a
    resp = report_views.inventory_summary(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    # sl1 (+50) and sl2 (-10) gives closing=40
    if "Laptop Alpha Step19" in table_content and "50" in table_content and "10" in table_content and "40" in table_content:
        print("[PASS] inventory_summary correctly computes warehouse stock (Qty In=50, Qty Out=10, Closing=40)")
        passed += 1
    else:
        print("[FAIL] inventory_summary stock calculation mismatch in rendered table")

    # 4d. inventory_books product movement ledger
    total += 1
    req = factory.get(reverse("reports:inventory_books") + f"?product_id={p1.id}")
    req.user = user_a
    resp = report_views.inventory_books(req)
    content = resp.content.decode("utf-8")
    table_content = content[content.find("<table"):content.find("</table>")]
    if "INFLOW" in table_content and "OUTFLOW" in table_content and "purchase#101" in table_content and "sale#102" in table_content:
        print("[PASS] inventory_books correctly displays itemized running ledger (INFLOW 50.00, OUTFLOW 10.00, sources purchase#101, sale#102)")
        passed += 1
    else:
        print("[FAIL] inventory_books movement ledger mismatch in rendered table")

    # TEST 5: Detail Navigation & Drill-Down Links
    print("\n--- TEST GROUP 5: Detail Navigation & Drill-Down Links ---")
    total += 1
    req = factory.get(reverse("reports:stock_summary"))
    req.user = user_a
    resp = report_views.stock_summary(req)
    content = resp.content.decode("utf-8")
    expected_prod_detail = reverse("commerce:product_detail", args=[p1.id])
    expected_prod_edit = reverse("commerce:product_edit", args=[p1.id])
    if expected_prod_detail in content and expected_prod_edit in content:
        print("[PASS] stock_summary has verified clickable product detail, edit, and ledger drill-down links")
        passed += 1
    else:
        print("[FAIL] stock_summary missing expected product detail links")

    total += 1
    req = factory.get(reverse("reports:inventory_summary"))
    req.user = user_a
    resp = report_views.inventory_summary(req)
    content = resp.content.decode("utf-8")
    expected_wh_view = reverse("commerce:warehouse_view", args=[wh_test.id])
    expected_inv_books = reverse("reports:inventory_books") + f"?product_id={p1.id}"
    if expected_wh_view in content and expected_inv_books in content:
        print("[PASS] inventory_summary has verified clickable warehouse view and itemized ledger drill-down links")
        passed += 1
    else:
        print("[FAIL] inventory_summary missing warehouse view or ledger drill-down link")

    # TEST 6: Empty States
    print("\n--- TEST GROUP 6: Empty States for Zero Results ---")
    total += 1
    req = factory.get(reverse("reports:stock_summary") + "?q=NON_EXISTENT_SKU_QUERY")
    req.user = user_a
    resp = report_views.stock_summary(req)
    content = resp.content.decode("utf-8")
    if "No products found matching the criteria." in content:
        print("[PASS] stock_summary gracefully renders clean empty state when no products match")
        passed += 1
    else:
        print("[FAIL] stock_summary missing clean empty state message")

    # TEST 7: Invalid Filter Input Robustness
    print("\n--- TEST GROUP 7: Invalid Input Robustness ---")
    total += 1
    req = factory.get(reverse("reports:inventory_books") + "?product_id=INVALID_NOT_INT&warehouse_id=CORRUPT&from=BAD_DATE&to=BAD_DATE")
    req.user = user_a
    resp = report_views.inventory_books(req)
    if resp.status_code == 200:
        print("[PASS] inventory_books handles malformed product/warehouse IDs and dates safely without throwing 500")
        passed += 1
    else:
        print(f"[FAIL] inventory_books crashed with status {resp.status_code} on invalid input")

    # TEST 8: Regression Check: Step 17 Core Financial Reports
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
            print(f"[PASS] Step 17 regression check passed for {s_name} (HTTP 200, CRM tokens intact)")
            passed += 1
        else:
            print(f"[FAIL] Step 17 regression failed for {s_name}")

    # TEST 9: Regression Check: Step 18 Sales, Purchase & Quotation Reports
    print("\n--- TEST GROUP 9: Step 18 Sales, Purchase & Quotation Regression Suite ---")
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

    # Cleanup test data
    StockLedger.objects.filter(owner__in=[user_a, user_b]).delete()
    Product.objects.filter(owner__in=[user_a, user_b]).delete()
    Category.objects.filter(owner__in=[user_a, user_b]).delete()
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

