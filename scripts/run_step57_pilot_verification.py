import sys
import os
from pathlib import Path
from decimal import Decimal
from datetime import time, timedelta

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.utils import timezone
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.http import Http404
from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
from reports.services.scheduled_delivery_service import (
    execute_single_delivery_schedule,
    is_schedule_due_for_execution,
)
from reports.views import (
    scheduled_delivery_execute_now_view,
    scheduled_delivery_edit_view,
    scheduled_delivery_delete_view,
)

User = get_user_model()

print("=" * 75)
print("BILLENTRA STEP 57 — CONTROLLED PRODUCTION ROLLOUT & LIVE DELIVERY PILOT")
print("=" * 75)

# 1. Inspect and Select Pilot Tenant
pilot_user = User.objects.get(username="Shadab")
unauthorized_user = User.objects.get(username="crm360demo")
print(f"Pilot Tenant User: {pilot_user.username} (ID: {pilot_user.id})")
print(f"Unauthorized Auditor User: {unauthorized_user.username} (ID: {unauthorized_user.id})")

# 2. Pilot Schedule Creation with Explicit Opt-In
# Check or create verified test schedule
schedule, created = ScheduledReportDelivery.objects.get_or_create(
    name="Pilot Daily Reconciliation - Production Rollout",
    owner=pilot_user,
    defaults={
        "frequency": "daily",
        "execution_time": time(9, 0),
        "timezone_name": "Asia/Kolkata",
        "channel": "both",
        "recipient_emails": "pilot-audit@billentra.com, finance-lead@billentra.com",
        "recipient_whatsapps": "+919876543210",
        "include_roj_namcha": True,
        "include_bank_book": True,
        "include_receipt_report": True,
        "include_trial_balance": True,
        "include_profit_loss": True,
        "include_balance_sheet": True,
        "attach_pdf": True,
        "attach_excel": True,
        "is_active": True,  # Explicitly opted in for this pilot
    }
)

if not created:
    schedule.is_active = True
    schedule.recipient_emails = "pilot-audit@billentra.com, finance-lead@billentra.com"
    schedule.recipient_whatsapps = "+919876543210"
    schedule.last_idempotency_key = ""  # Reset for fresh controlled test
    schedule.is_locked = False
    schedule.save()

print(f"\nPilot Schedule Configured:")
print(f"  Schedule ID: {schedule.id}")
print(f"  Name: {schedule.name}")
print(f"  Is Active (Opt-In): {schedule.is_active}")
print(f"  Recipients Email: {schedule.recipient_emails}")
print(f"  Recipients WhatsApp: {schedule.recipient_whatsapps}")
print(f"  Channel: {schedule.channel}")
print(f"  Attachments: PDF={schedule.attach_pdf}, Excel={schedule.attach_excel}")

# 3. Test Inactive / Disabled Safety
inactive_schedule, _ = ScheduledReportDelivery.objects.get_or_create(
    name="Inactive Pilot Schedule - Safety Test",
    owner=pilot_user,
    defaults={
        "frequency": "daily",
        "execution_time": time(9, 0),
        "timezone_name": "Asia/Kolkata",
        "channel": "both",
        "recipient_emails": "unapproved@external.com",
        "is_active": False,  # Opted OUT
    }
)
inactive_schedule.is_active = False
inactive_schedule.save()

is_due_inactive, reason_inactive = is_schedule_due_for_execution(inactive_schedule, now=timezone.now())
print(f"\nInactive Schedule Safety Verification:")
print(f"  Schedule #{inactive_schedule.id} (Active=False): Due={is_due_inactive}, Reason='{reason_inactive}'")
assert is_due_inactive is False, "Inactive schedule must never be due!"
print("  [PASS] Inactive schedules are strictly blocked from execution.")

# 4. Controlled Execution of Pilot Delivery
print(f"\nExecuting Live Pilot Delivery for Schedule #{schedule.id}...")
pilot_log = execute_single_delivery_schedule(schedule.id, force=True)

print(f"Pilot Execution Result:")
print(f"  Log ID: {pilot_log.id}")
print(f"  Status: {pilot_log.status}")
print(f"  Reconciliation Successful: {pilot_log.is_reconciled}")
print(f"  Variance Amount: {pilot_log.variance_amount}")
print(f"  Summary Metrics: {pilot_log.summary_metrics}")
print(f"  Generated PDF: {pilot_log.generated_pdf_name}")
print(f"  Generated Excel: {pilot_log.generated_excel_name}")
print(f"  Email Delivered: {pilot_log.email_delivered}")
print(f"  Email Response: {pilot_log.email_response}")
print(f"  WhatsApp Delivered: {pilot_log.whatsapp_delivered}")
print(f"  WhatsApp Response: {pilot_log.whatsapp_response}")
print(f"  Provider Response / Details: {pilot_log.error_details}")

# Verify log record created and attachments checked
assert pilot_log.is_reconciled is True, "Accounting reconciliation must be 100% verified!"
assert pilot_log.variance_amount == Decimal("0.00"), "Reconciliation variance must be exactly 0.00!"
print("  [PASS] Accounting reconciliation completed with zero discrepancy.")

# 5. Duplicate Prevention in the same period
schedule.refresh_from_db()
print(f"\nDuplicate Prevention Test:")
print(f"  Persisted Idempotency Key: {schedule.last_idempotency_key}")
second_log = execute_single_delivery_schedule(schedule.id, force=False)
print(f"  Second Execution Status: {second_log.status}")
print(f"  Second Execution Reason: {second_log.error_details}")
assert second_log.status == "skipped", "Second execution in same period must be skipped!"
print("  [PASS] Duplicate delivery prevented via period idempotency token.")

# 6. Concurrency & Stale Lock Recovery Test
print(f"\nConcurrency & Stale Lock Recovery Test:")
schedule.is_locked = True
schedule.locked_at = timezone.now() - timedelta(minutes=10) # 10 minutes ago (stale)
schedule.save(update_fields=['is_locked', 'locked_at'])

print(f"  Simulating stale lock (locked 10 mins ago)...")
stale_lock_log = execute_single_delivery_schedule(schedule.id, force=True)
print(f"  Stale Lock Recovery Status: {stale_lock_log.status}")
assert stale_lock_log.status in ["success", "failed_delivery"], "Stale lock must be recovered and executed!"
print("  [PASS] Stale lock older than 5 minutes was cleanly superseded.")

# 7. Multi-Tenant Security & Unauthorized Operations
print(f"\nMulti-Tenant Access Isolation Verification:")
factory = RequestFactory()

# Test Unauthorized Execute Now
req_run = factory.post(f"/reports/delivery/schedules/{schedule.id}/execute/")
req_run.user = unauthorized_user
try:
    resp_run = scheduled_delivery_execute_now_view(req_run, schedule.id)
    assert resp_run.status_code == 404, "Cross-tenant Execute Now must return HTTP 404!"
except Http404:
    print("  [PASS] Unauthorized Execute Now raised Http404 (Access Blocked).")

# Test Unauthorized Edit
req_edit = factory.get(f"/reports/delivery/schedules/{schedule.id}/edit/")
req_edit.user = unauthorized_user
try:
    resp_edit = scheduled_delivery_edit_view(req_edit, schedule.id)
    assert resp_edit.status_code == 404, "Cross-tenant Edit must return HTTP 404!"
except Http404:
    print("  [PASS] Unauthorized Edit raised Http404 (Access Blocked).")

# Test Unauthorized Delete
req_del = factory.post(f"/reports/delivery/schedules/{schedule.id}/delete/")
req_del.user = unauthorized_user
try:
    resp_del = scheduled_delivery_delete_view(req_del, schedule.id)
    assert resp_del.status_code == 404, "Cross-tenant Delete must return HTTP 404!"
except Http404:
    print("  [PASS] Unauthorized Delete raised Http404 (Access Blocked).")

print("  [PASS] Cross-tenant boundaries strictly enforced (All raise Http404 Not Found).")

# 8. Clean up pilot test schedule or keep safe
schedule.is_active = False # Deactivate post-pilot for controlled opt-in safety
schedule.save(update_fields=['is_active'])
print(f"\nPilot post-test state: Schedule #{schedule.id} deactivated (is_active=False) for safety.")
print("=" * 75)
print("ALL PILOT TESTS COMPLETED SUCCESSFULLY!")
print("=" * 75)
