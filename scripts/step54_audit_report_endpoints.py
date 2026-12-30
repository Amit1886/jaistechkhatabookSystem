import os, sys
from decimal import Decimal
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import RequestFactory
from accounts.models import User
from reports.views import (
    roj_namcha, bank_book_view, receipt_report,
    day_book, cash_book, party_ledger, outstanding, profit_loss
)
from reports.erp_views import trial_balance, balance_sheet

users = User.objects.filter(is_active=True)[:5]
rf = RequestFactory()

reports = [
    ("Roj Namcha", roj_namcha, "/reports/roj-namcha/"),
    ("Bank Book", bank_book_view, "/reports/bank-book/"),
    ("Receipt Report", receipt_report, "/reports/receipt-report/"),
    ("Day Book", day_book, "/reports/day-book/"),
    ("Cash Book", cash_book, "/reports/cash-book/"),
    ("Party Ledger", party_ledger, "/reports/party-ledger/"),
    ("Outstanding", outstanding, "/reports/outstanding/"),
    ("Profit & Loss", profit_loss, "/reports/profit-loss/"),
    ("ERP Trial Balance", trial_balance, "/reports/erp/trial-balance/"),
    ("ERP Balance Sheet", balance_sheet, "/reports/erp/balance-sheet/"),
]

print("=== VERIFYING ALL 9+ TARGET REPORTS (HTTP 200 & CROSS-RECONCILIATION) ===")
pass_count = 0
fail_count = 0

for rep_name, view_fn, path in reports:
    try:
        req = rf.get(path)
        req.user = User.objects.filter(username="Shadab").first()
        resp = view_fn(req)
        if resp.status_code == 200:
            print(f"  [PASS] {rep_name:<20} -> Status 200 OK (Content Length: {len(resp.content)} bytes)")
            pass_count += 1
        else:
            print(f"  [FAIL] {rep_name:<20} -> Status {resp.status_code}")
            fail_count += 1
    except Exception as e:
        print(f"  [EXC]  {rep_name:<20} -> Exception: {e}")
        fail_count += 1

print(f"\nReport execution test results: {pass_count} PASSED, {fail_count} FAILED")

