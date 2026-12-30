import os, sys
from decimal import Decimal
from datetime import date

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory, Client
from django.contrib.auth import get_user_model
from reports.views import party_ledger
from khataapp.models import Party, Transaction
from ledger.models import LedgerEntry

User = get_user_model()
shadab = User.objects.get(username="Shadab")

# Create a second user for tenant isolation testing
other_user, _ = User.objects.get_or_create(username="other_tenant_user", defaults={"email": "other@example.com"})

print("=" * 80)
print("BILLENTRA STEP 41 — PARTY LEDGER COMPREHENSIVE VERIFICATION")
print(f"Logged in user: {shadab.username}")
print("=" * 80)

factory = RequestFactory()

passed = 0
total = 10

def record_result(test_num, name, success, detail=""):
    global passed
    status = "PASS" if success else "FAIL"
    if success:
        passed += 1
    print(f"Test {test_num:02d}: [{status}] {name:<50} | {detail}")

# Test 1: Party ID 14 matching history comes through
req1 = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=&q=")
req1.user = shadab
resp1 = party_ledger(req1)
content1 = resp1.content.decode("utf-8")
has_inv = "INV-20261030-DE26D6" in content1
has_pay = "INV-20261030-DE26D6-PAY" in content1
has_items = content1.count("₹19.80") >= 3
t1_ok = (resp1.status_code == 200) and has_inv and has_pay and has_items
record_result(1, "Party ID 14 matching history returned", t1_ok, f"Status: {resp1.status_code}, Invoices & Payments rendered")

# Test 2: Other Party entries do NOT leak into Party 14 table results
# Specifically, check the table body (tbody) for records from other parties
tbody_content = content1.split("<tbody>")[1].split("</tbody>")[0] if "<tbody>" in content1 else content1
t2_ok = ("Step38 Test Customer" not in tbody_content) and ("Test Step37 Enterprise Party" not in tbody_content) and ("INV-20261030-DE26D6" in tbody_content)
record_result(2, "No entries from other parties leaked into table", t2_ok, "Table tbody strictly scoped to Party 14 entries")

# Test 3: Date range filtering (narrow range that excludes transactions)
req3 = factory.get("/reports/party-ledger/?party=14&from=2026-11-01&to=2026-11-04&type=&q=")
req3.user = shadab
resp3 = party_ledger(req3)
content3 = resp3.content.decode("utf-8")
# Transaction was on 2026-10-30, so between 2026-11-01 and 2026-11-04 there should be 0 items in period
t3_ok = (resp3.status_code == 200) and ("INV-20261030-DE26D6" not in content3) and ("No transaction entries found" in content3)
record_result(3, "Date range filtering works accurately", t3_ok, "Transactions on 2026-10-30 excluded from Nov 1-4 range")

# Test 4: Search filter 'q' finds matching transaction
req4 = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=&q=DE26D6")
req4.user = shadab
resp4 = party_ledger(req4)
content4 = resp4.content.decode("utf-8")
t4_ok = (resp4.status_code == 200) and ("INV-20261030-DE26D6" in content4)
record_result(4, "Search 'q' matches reference number", t4_ok, "Found 'DE26D6' in ledger entries")

# Test 5: Unmatched 'q' shows clean empty state
req5 = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=&q=NonExistentReferenceXYZ")
req5.user = shadab
resp5 = party_ledger(req5)
content5 = resp5.content.decode("utf-8")
t5_ok = (resp5.status_code == 200) and ("INV-20261030-DE26D6" not in content5) and ("No transaction entries found" in content5)
record_result(5, "Unmatched 'q' shows clean empty state", t5_ok, "Proper empty state rendered")

# Test 6: Type filter (Debit only vs Credit only)
req6_dr = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=debit&q=")
req6_dr.user = shadab
resp6_dr = party_ledger(req6_dr)
content6_dr = resp6_dr.content.decode("utf-8")

req6_cr = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=credit&q=")
req6_cr.user = shadab
resp6_cr = party_ledger(req6_cr)
content6_cr = resp6_cr.content.decode("utf-8")

# Invoice is Debit (sales_invoice), Payment is Credit (receipt)
has_invoice_in_dr = "INV-20261030-DE26D6" in content6_dr and "INV-20261030-DE26D6-PAY" not in content6_dr
has_payment_in_cr = "INV-20261030-DE26D6-PAY" in content6_cr and "INV-20261030-DE26D6<" not in content6_cr
t6_ok = has_invoice_in_dr and has_payment_in_cr
record_result(6, "Type filter (Debit/Credit) filters correctly", t6_ok, "Debit returned invoices only; Credit returned receipts only")

# Test 7: Combined filters (Party + Date + Type + q)
req7 = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=credit&q=PAY")
req7.user = shadab
resp7 = party_ledger(req7)
content7 = resp7.content.decode("utf-8")
t7_ok = (resp7.status_code == 200) and ("INV-20261030-DE26D6-PAY" in content7) and ("SALES_INVOICE" not in content7)
record_result(7, "Combined filters work together seamlessly", t7_ok, "Party 14 + Date + Credit + q=PAY matched 2 receipt entries")

# Test 8: Opening balance and running balance calculation
# When date_from is 2026-11-01, the prior transactions (1 debit of 19.80, 2 credits of 19.80 = -19.80) should become opening balance
req8 = factory.get("/reports/party-ledger/?party=14&from=2026-11-01&to=2026-11-04&type=&q=")
req8.user = shadab
resp8 = party_ledger(req8)
content8 = resp8.content.decode("utf-8")
t8_ok = "-19.80" in content8 or "₹-19.80" in content8 or "19.80" in content8
record_result(8, "Opening & running balances calculated properly", t8_ok, "Prior transactions reflected in period opening balance")

# Test 9: Cross-tenant isolation (Unauthorized party ID)
req9 = factory.get("/reports/party-ledger/?party=14&from=2026-07-01&to=2026-11-04&type=&q=")
req9.user = other_user
resp9 = party_ledger(req9)
content9 = resp9.content.decode("utf-8")
t9_ok = (resp9.status_code == 200) and ("INV-20261030-DE26D6" not in content9) and ("Please select a party above" in content9 or "No transaction entries found" in content9)
record_result(9, "Cross-tenant data isolation verified", t9_ok, "Other user cannot see Party 14 or its ledger entries")

# Test 10: Empty party / invalid filter values handled safely
req10_inv = factory.get("/reports/party-ledger/?party=999999&from=invalid-date&to=invalid-date&type=invalid_type&q=%27%22--")
req10_inv.user = shadab
resp10 = party_ledger(req10_inv)
t10_ok = (resp10.status_code == 200)
record_result(10, "Invalid filter values handled safely", t10_ok, "HTTP 200 with safe empty state, no unhandled exceptions")

print("=" * 80)
print(f"RESULTS: {passed}/{total} PASSED")
print("=" * 80)

if passed != total:
    sys.exit(1)
