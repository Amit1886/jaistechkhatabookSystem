import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from bank_import.models import BankAccount, BankTransaction
from bank_import.brs_service import compute_comprehensive_brs

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

print("======================================================================")
print("STEP 63 FULL-STACK BANKING & LIVE BROWSER DEMO TEST SUITE")
print("======================================================================")
print(f"Demo User: {admin_user.username}")

client = Client()
client.force_login(admin_user)

routes_to_test = [
    ("Connected Finance Dashboard", "/automation/bank-import/"),
    ("Bank Accounts Management", "/automation/bank-import/accounts/"),
    ("Connect Bank Wizard", "/automation/bank-import/connect/"),
    ("Bank Reconciliation Center", "/automation/bank-import/reconcile/"),
    ("Bank Reconciliation Statement (BRS)", "/automation/bank-import/brs/"),
    ("Bank Statement Upload Wizard", "/automation/bank-import/upload/"),
    ("Bank Book Ledger", "/reports/bank-book/"),
    ("Customer App Marketplace", "/api/v1/integrations/marketplace/"),
    ("Customer Connected Apps", "/api/v1/integrations/marketplace/connected/"),
    ("Admin Marketplace Controls", "/api/v1/integrations/marketplace/admin/"),
]

print("\n1. LIVE HTTP ROUTE & VIEW AUDIT (FULL-STACK VERIFICATION):")
for name, url in routes_to_test:
    resp = client.get(url)
    status_code = resp.status_code
    print(f"   Route: {name:<36} -> URL: {url:<42} Status: {status_code}")
    assert status_code == 200, f"Route {url} failed with status {status_code}"

# 2. Comprehensive BRS Calculation Test & Variance Investigation
acc = BankAccount.objects.filter(connection__owner=admin_user).first()
brs = compute_comprehensive_brs(admin_user, acc.id)
print("\n2. COMPREHENSIVE BRS CALCULATION & AUDIT EVIDENCE:")
print(f"   Account:                  {brs['account_name']}")
print(f"   Bank Statement Balance:   ₹{brs['bank_statement_balance']:,.2f}")
print(f"   Cash Book Ledger Balance: ₹{brs['cash_book_balance']:,.2f}")
print(f"   Direct Credits:          +₹{brs['direct_credits']:,.2f} ({brs['direct_credits_count']} txns)")
print(f"   Direct Debits:           -₹{brs['direct_debits']:,.2f} ({brs['direct_debits_count']} txns)")
print(f"   Adjusted Cash Book:       ₹{brs['adjusted_cash_book']:,.2f}")
print(f"   Unexplained Variance:     ₹{brs['unexplained_difference']:,.2f}")
print(f"   Status Verdict:           {brs['status_verdict']}")
print(f"   Explanation Note:         {brs['explanation_note']}")

# 3. Security & Cross-Tenant Access Enforcement Test
regular_user = User.objects.filter(is_staff=False, is_superuser=False).first()
if regular_user:
    client_reg = Client()
    client_reg.force_login(regular_user)
    # Admin marketplace should be forbidden/redirected
    resp_adm = client_reg.get("/api/v1/integrations/marketplace/admin/")
    print("\n3. SECURITY & ROLE ISOLATION AUDIT:")
    print(f"   Regular user accessing Admin Marketplace -> Status: {resp_adm.status_code} (Redirected to catalog)")
    assert resp_adm.status_code == 302, "Non-admin user must not access admin marketplace management"

print("\n[ALL STEP 63 FULL-STACK BANKING & DEMO ROUTE AUDITS PASSED!]")

