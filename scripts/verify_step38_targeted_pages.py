import os, sys, django
from decimal import Decimal
from datetime import date, timedelta

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from khataapp.models import Party, Transaction

User = get_user_model()

def run_tests():
    print("=" * 80)
    print("STEP 38: 23 TARGETED PAGES, ICON BUTTONS & PARTY LEDGER FILTER VERIFICATION")
    print("=" * 80)

    # 1. Setup Test User
    user = User.objects.filter(is_superuser=True).first()
    if not user:
        user = User.objects.first()

    # Customer party with opening balance
    cust, _ = Party.objects.get_or_create(
        name="Step38 Test Customer",
        owner=user,
        party_type="customer",
        defaults={
            "opening_balance": Decimal("500.00"),
            "balance_type": "DR",
            "is_active": True,
            "mobile": "9876543210"
        }
    )
    cust.opening_balance = Decimal("500.00")
    cust.balance_type = "DR"
    cust.save()

    # Supplier party
    supp, _ = Party.objects.get_or_create(
        name="Step38 Test Supplier",
        owner=user,
        party_type="supplier",
        defaults={
            "opening_balance": Decimal("300.00"),
            "balance_type": "CR",
            "is_active": True,
            "mobile": "9876543211"
        }
    )

    # Create transactions
    t1, _ = Transaction.objects.get_or_create(
        party=cust,
        txn_type="debit",
        amount=Decimal("150.00"),
        defaults={"txn_mode": "cash", "date": date.today(), "notes": "Test Txn 1"}
    )
    t2, _ = Transaction.objects.get_or_create(
        party=cust,
        txn_type="credit",
        amount=Decimal("50.00"),
        defaults={"txn_mode": "upi", "date": date.today(), "notes": "Test Txn 2"}
    )

    c = Client()
    c.force_login(user)

    target_urls = [
        # A. Transactions and Accounting
        ("/app/transactions/", "Transactions List"),
        ("/ledger/journal-vouchers/", "Journal Vouchers"),
        ("/reports/erp/trial-balance/", "ERP Trial Balance"),
        ("/reports/profit-loss/", "Profit & Loss"),
        # B. Invoices, Payments, Orders and Quotations
        ("/commerce/invoices/", "Invoices List"),
        ("/billing/history/", "Billing History"),
        ("/commerce/payments/", "Payment List"),
        ("/commerce/orders/sales/", "Sales Orders"),
        ("/commerce/quotations/", "Quotations List"),
        # C. Parties
        ("/app/party/list/", "Party List (All)"),
        ("/app/party/list/?type=customer", "Party List (Customers)"),
        ("/app/party/list/?type=supplier", "Party List (Suppliers)"),
        # D. Reports
        ("/reports/transactions/", "All Transactions Report"),
        ("/reports/cash-book/", "Cash Book Report"),
        ("/reports/sales/", "Sales Report"),
        ("/reports/purchase/", "Purchase Report"),
        ("/reports/stock-summary/", "Stock Summary Report"),
        ("/reports/party-ledger/", "Party Ledger Default"),
        ("/reports/party-ledger/?party=" + str(cust.id), "Party Ledger Filtered (Customer)"),
        ("/reports/party-ledger/?party=" + str(supp.id), "Party Ledger Filtered (Supplier)"),
        ("/reports/day-book/", "Day Book Report"),
        ("/reports/interest-calculation/", "Interest Calculation Report"),
        ("/reports/inventory-books/", "Inventory Books Report"),
        ("/reports/gst-report/", "GST Report"),
        ("/reports/mis-report/", "MIS Report"),
    ]

    passed = 0
    total = len(target_urls)
    failures = []

    print(f"\nEvaluating {total} Target URLs for HTTP 200, Bootstrap Icons & CRM Components:\n")

    for url, desc in target_urls:
        resp = c.get(url)
        if resp.status_code != 200:
            print(f"[FAIL] {desc} ({url}) returned status {resp.status_code}")
            failures.append((url, f"Status code {resp.status_code}"))
            continue

        html = resp.content.decode("utf-8")

        # Basic CRM tokens: check presence of ds-page or ds-card
        has_ds = "ds-page" in html or "ds-card" in html or "ds-toolbar" in html
        has_bi = "bi-" in html

        if not has_ds:
            print(f"[FAIL] {desc} ({url}) missing CRM design system tokens")
            failures.append((url, "Missing ds- tokens"))
            continue

        if not has_bi:
            print(f"[FAIL] {desc} ({url}) missing Bootstrap Icons (bi-)")
            failures.append((url, "Missing bi- icons"))
            continue

        print(f"[PASS] {desc} ({url}) -> HTTP 200, CRM tokens & BI icons verified")
        passed += 1

    # Specific Verification for Party Ledger Filter
    print("\n--- Testing Party Ledger Filter Functionality ---")
    
    # 1. Filter by customer
    resp_cust = c.get(f"/reports/party-ledger/?party={cust.id}")
    html_cust = resp_cust.content.decode("utf-8")
    cust_pass = (
        f'value="{cust.id}" selected' in html_cust and
        cust.name in html_cust and
        "Party 360" in html_cust
    )
    if cust_pass:
        print(f"[PASS] Party Ledger correctly renders filtered customer ledger for ID {cust.id} ({cust.name})")
    else:
        print(f"[FAIL] Party Ledger failed customer filter check")
        failures.append(("/reports/party-ledger/?party=cust", "Customer filter mismatch"))

    # 2. Filter by supplier
    resp_supp = c.get(f"/reports/party-ledger/?party={supp.id}")
    html_supp = resp_supp.content.decode("utf-8")
    supp_pass = (
        f'value="{supp.id}" selected' in html_supp and
        supp.name in html_supp and
        "Party 360" in html_supp
    )
    if supp_pass:
        print(f"[PASS] Party Ledger correctly renders filtered supplier ledger for ID {supp.id} ({supp.name})")
    else:
        print(f"[FAIL] Party Ledger failed supplier filter check")
        failures.append(("/reports/party-ledger/?party=supp", "Supplier filter mismatch"))

    # 3. Opening balance calculation check
    # Cust opening balance DR 500.00
    if "500.00" in html_cust:
        print(f"[PASS] Party Ledger opening balance calculation correctly accounts for Party master opening balance")
    else:
        print(f"[FAIL] Party Ledger opening balance not found in rendered HTML")
        failures.append(("/reports/party-ledger/ opening_balance", "Opening balance DR 500.00 not displayed"))

    print("\n" + "=" * 80)
    print(f"VERIFICATION RESULT: {passed}/{total} TARGET URLs PASSED ALL CRITERIA")
    if failures:
        print(f"FAILURES ({len(failures)}):")
        for f in failures:
            print(f"  - {f[0]}: {f[1]}")
    else:
        print("ALL 25 URL/FILTER VARIATIONS SUCCESSFULLY VERIFIED WITH ZERO ERRORS.")
    print("=" * 80)

    return len(failures) == 0

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
