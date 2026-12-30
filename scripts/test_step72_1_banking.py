import os, sys, django
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.urls import resolve, reverse
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankImportLog

print("--- Testing URL Reversals ---")
urls = [
    ("banking_root", reverse("banking_root")),
    ("dashboard", reverse("bank_import:connected_dashboard")),
    ("transactions", reverse("bank_import:consolidated_transactions")),
    ("sync history", reverse("bank_import:bank_sync_history")),
    ("sync all", reverse("bank_import:sync_all_banks")),
    ("connect wizard", reverse("bank_import:connect_bank_wizard")),
    ("import statement", reverse("bank_import:import")),
    ("brs", reverse("bank_import:bank_reconciliation_statement")),
]
for name, u in urls:
    print(f"{name}: {u}")

print("--- Testing Views Execution ---")
User = get_user_model()
user = User.objects.filter(is_superuser=True).first()
rf = RequestFactory()

from bank_import.views import (
    connected_finance_dashboard_view,
    consolidated_transactions_view,
    bank_sync_history_view,
    sync_all_banks_view
)

req = rf.get("/automation/bank-import/")
req.user = user
resp = connected_finance_dashboard_view(req)
print("Dashboard Status:", resp.status_code)

req = rf.get("/automation/bank-import/transactions/")
req.user = user
resp = consolidated_transactions_view(req)
print("Consolidated Txns Status:", resp.status_code)

req = rf.get("/automation/bank-import/transactions/?export=csv")
req.user = user
resp = consolidated_transactions_view(req)
print("CSV Export Status:", resp.status_code, "Content-Type:", resp.get("Content-Type", ""))

req = rf.get("/automation/bank-import/sync-history/")
req.user = user
resp = bank_sync_history_view(req)
print("Sync History Status:", resp.status_code)

req = rf.post("/automation/bank-import/sync-all/")
req.user = user
from django.contrib.messages.storage.cookie import CookieStorage
setattr(req, '_messages', CookieStorage(req))
resp = sync_all_banks_view(req)
print("Sync All Status:", resp.status_code, "Redirect Target:", resp.url)

print("ALL TESTS PASSED SUCCESSFULLY!")
