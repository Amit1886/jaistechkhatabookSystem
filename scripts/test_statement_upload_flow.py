import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from bank_import.models import BankAccount, BankTransaction, BankImportLog
from bank_import.views import bank_statement_import

User = get_user_model()
user = User.objects.filter(is_superuser=True).first() or User.objects.first()
print(f"Using user: {user.username}")

account = BankAccount.objects.filter(connection__owner=user, connection__bank__bank_code="HDFC").first()
print(f"Target account: {account.id} ({account.account_number_masked})")

csv_path = Path(__file__).resolve().parent / "test_statement_step73_4.csv"
with open(csv_path, "rb") as f:
    content = f.read()

rf = RequestFactory()

# 1. Preview request
upload_file = SimpleUploadedFile("test_statement_step73_4.csv", content, content_type="text/csv")
req = rf.post("/automation/bank-import/upload/", data={"file": upload_file, "account": str(account.id)})
req.user = user
setattr(req, "session", {})
setattr(req, "_messages", FallbackStorage(req))

resp = bank_statement_import(req)
print(f"Preview response status: {resp.status_code}")

log = BankImportLog.objects.filter(owner=user).order_by("-id").first()
print(f"Created log ID: {log.id}, status: {log.status}, summary: {log.summary}")

# 2. Confirm import request
req_confirm = rf.post("/automation/bank-import/upload/", data={
    "confirm": "1",
    "bulk_token": str(log.id),
    "target_account_id": str(account.id)
})
req_confirm.user = user
setattr(req_confirm, "session", {})
setattr(req_confirm, "_messages", FallbackStorage(req_confirm))

resp_confirm = bank_statement_import(req_confirm)
print(f"Confirm response status: {resp_confirm.status_code}")

log.refresh_from_db()
print(f"Updated log status: {log.status}, summary: {log.summary}")

# 3. Check created BankTransaction records
new_txns = BankTransaction.objects.filter(account=account, reference_number__in=["UPI20261115881", "NEFT20261115771", "CHG20261115001"])
print(f"Created new BankTransactions count: {new_txns.count()}")
for t in new_txns:
    print(f" - ID {t.id}: {t.transaction_date} | {t.amount} ({t.transaction_type}) | Ref: {t.reference_number} | ProviderID: {t.provider_transaction_id}")

# 4. Test duplicate upload
upload_file_dup = SimpleUploadedFile("test_statement_step73_4.csv", content, content_type="text/csv")
req_dup_preview = rf.post("/automation/bank-import/upload/", data={"file": upload_file_dup, "account": str(account.id)})
req_dup_preview.user = user
setattr(req_dup_preview, "session", {})
setattr(req_dup_preview, "_messages", FallbackStorage(req_dup_preview))
bank_statement_import(req_dup_preview)

dup_log = BankImportLog.objects.filter(owner=user).order_by("-id").first()
req_dup_confirm = rf.post("/automation/bank-import/upload/", data={
    "confirm": "1",
    "bulk_token": str(dup_log.id),
    "target_account_id": str(account.id)
})
req_dup_confirm.user = user
setattr(req_dup_confirm, "session", {})
setattr(req_dup_confirm, "_messages", FallbackStorage(req_dup_confirm))
bank_statement_import(req_dup_confirm)

dup_log.refresh_from_db()
print(f"Duplicate upload log summary: {dup_log.summary}")
print(f"Deduplication test: skipped={dup_log.summary.get('skipped')}, created={dup_log.summary.get('created')}")
