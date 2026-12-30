import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.contrib.auth import get_user_model
from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
from reports.services.scheduled_delivery_service import (
    is_schedule_due_for_execution,
    perform_full_accounting_reconciliation,
    generate_reconciliation_pdf,
    generate_reconciliation_excel,
)

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()

print("=== 1. TEST TIMEZONE & DUE CALCULATION ===")
sched = ScheduledReportDelivery.objects.filter(owner=shadab).first()
due, reason = is_schedule_due_for_execution(sched)
print(f"Schedule '{sched.name}' Due: {due}, Reason: {reason}")

print("\n=== 2. TEST RECONCILIATION DATA ENGINE ===")
metrics = perform_full_accounting_reconciliation(shadab)
print(f"Reconciliation Status: Balanced={metrics['is_reconciled']}, Discrepancy={metrics['trial_balance_discrepancy']}")
print(f"Trial Balance: Debit={metrics['trial_balance_debit']}, Credit={metrics['trial_balance_credit']}")

print("\n=== 3. TEST ATTACHMENT GENERATION (PDF & EXCEL) ===")
pdf_bytes = generate_reconciliation_pdf(metrics, shadab)
print(f"Generated PDF size: {len(pdf_bytes)} bytes")

excel_bytes = generate_reconciliation_excel(metrics, shadab)
print(f"Generated Excel size: {len(excel_bytes)} bytes")

print("\n=== 4. TEST SCHEDULE TOGGLE (PAUSE / RESUME) ===")
orig_state = sched.is_active
sched.is_active = not orig_state
sched.save(update_fields=['is_active'])
print(f"Toggled is_active to {sched.is_active}")
sched.is_active = False # Safe default OFF
sched.save(update_fields=['is_active'])
print(f"Returned to safe default: is_active={sched.is_active}")
