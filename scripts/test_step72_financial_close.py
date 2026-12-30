import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from decimal import Decimal
from datetime import date
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from ledger.models import FinancialPeriod, LedgerTransaction, LedgerAccount, LedgerEntry
from ledger.views import (
    financial_close_dashboard_view,
    financial_period_create_view,
    financial_period_detail_view,
    financial_period_close_view,
    financial_period_reopen_view,
)
from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance
from reports.services.scheduled_delivery_service import perform_full_accounting_reconciliation

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

print("=== 1. VERIFY FINANCIAL CLOSE DASHBOARD VIEW ===")
rf = RequestFactory()
req = rf.get("/ledger/financial-close/")
req.user = shadab
resp = financial_close_dashboard_view(req)
print("Dashboard Status Code:", resp.status_code)
assert resp.status_code == 200

print("\n=== 2. VERIFY FINANCIAL PERIOD DETAIL VIEW ===")
period = FinancialPeriod.objects.filter(owner=shadab).first()
req2 = rf.get(f"/ledger/financial-close/periods/{period.id}/")
req2.user = shadab
resp2 = financial_period_detail_view(req2, pk=period.id)
print("Detail Status Code:", resp2.status_code)
assert resp2.status_code == 200

print("\n=== 3. VERIFY BLOCKED PERIOD CLOSE ON BRS VARIANCE ===")
from django.contrib.messages.storage.fallback import FallbackStorage
setattr(req, "session", {})
setattr(req, "_messages", FallbackStorage(req))
req_close = rf.post(f"/ledger/financial-close/periods/{period.id}/close/", {"approval_notes": "Attempt close"})
req_close.user = shadab
setattr(req_close, "session", {})
setattr(req_close, "_messages", FallbackStorage(req_close))
resp_close = financial_period_close_view(req_close, pk=period.id)
period.refresh_from_db()
print("Post-close attempt status:", period.status, "(Expected: pending_evidence)")
assert period.status == FinancialPeriod.CloseStatus.PENDING_EVIDENCE

print("\n=== 4. TEST CLOSED-PERIOD POSTING GUARD IN sync_gl_transaction ===")
from ledger.services.posting import sync_gl_transaction, GLLine

# Temporarily mark a dummy period closed to test guard
test_period = FinancialPeriod.objects.create(
    owner=shadab,
    name="Test Closed Guard Period",
    start_date=date(2025, 1, 1),
    end_date=date(2025, 1, 31),
    status=FinancialPeriod.CloseStatus.CLOSED,
)
cash_acc = LedgerAccount.objects.filter(owner=shadab, code="CASH").first()
sales_acc = LedgerAccount.objects.filter(owner=shadab, code="SALES").first()

guard_triggered = False
try:
    sync_gl_transaction(
        owner=shadab,
        voucher_type="journal",
        reference_type="test.manual",
        reference_id=99999,
        date=date(2025, 1, 15),
        narration="Test closed posting guard",
        lines=[
            GLLine(account=cash_acc, debit=Decimal("100.00"), credit=Decimal("0.00")),
            GLLine(account=sales_acc, debit=Decimal("0.00"), credit=Decimal("100.00")),
        ]
    )
except ValueError as e:
    guard_triggered = True
    print("Successfully blocked transaction posting in closed period:", str(e))

assert guard_triggered, "Closed period posting guard should raise ValueError!"

# Clean up test_period
test_period.delete()
print("Test period deleted, posting guard verified.")

print("\n=== 5. VERIFY REOPENING AUDIT TRAIL ===")
# Mark period closed with mock variance 0 to verify reopen flow
period.status = FinancialPeriod.CloseStatus.CLOSED
period.save()

req_reopen = rf.post(f"/ledger/financial-close/periods/{period.id}/reopen/", {"reopening_reason": "Audit adjustment required for opening balance"})
req_reopen.user = shadab
setattr(req_reopen, "session", {})
setattr(req_reopen, "_messages", FallbackStorage(req_reopen))
financial_period_reopen_view(req_reopen, pk=period.id)
period.refresh_from_db()
print("Reopened status:", period.status, "| Reason:", period.reopening_reason, "| Reopened by:", period.reopened_by.username)
assert period.status == FinancialPeriod.CloseStatus.REOPENED

# Reset period back to in_progress
period.status = FinancialPeriod.CloseStatus.IN_PROGRESS
period.save()

print("\n=== ALL STEP 72 UNIT & WORKFLOW TESTS PASSED ===")
