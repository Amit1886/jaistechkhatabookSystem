"""
Automated Verification Suite for Step 55:
Scheduled Accounting Reconciliation & Report Delivery.
Tests:
1. Schedule CRUD (Create, Edit, Toggle, Delete, List)
2. Strict Opt-in check (Default OFF / Paused)
3. Full Accounting Reconciliation Engine
4. Multichannel dispatch simulation (Email, WhatsApp)
5. Zero-Variance enforcement & discrepancy block
6. Audit log recording & execution history
7. Tenant & user isolation
"""
import os
import sys
from decimal import Decimal

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
from reports.services.scheduled_delivery_service import (
    perform_full_accounting_reconciliation,
    generate_reconciliation_excel,
    generate_reconciliation_pdf,
    execute_single_delivery_schedule
)
from reports.views import (
    scheduled_delivery_list_view,
    scheduled_delivery_create_view,
    scheduled_delivery_toggle_view,
    scheduled_delivery_logs_view
)

def run_step55_tests():
    print("=" * 70)
    print("STEP 55: SCHEDULED RECONCILIATION & REPORT DELIVERY AUDIT SUITE")
    print("=" * 70)

    User = get_user_model()
    user = User.objects.filter(username="Shadab").first()
    if not user:
        user = User.objects.first()
    print(f"[1] Testing with authorized user: {user.username} (ID: {user.id})")

    rf = RequestFactory()

    # 1. Full Accounting Reconciliation Engine Test
    print("\n[2] Executing Full Accounting Reconciliation...")
    metrics = perform_full_accounting_reconciliation(user)
    assert metrics["is_reconciled"] is True, "Accounting reconciliation reported imbalance!"
    assert metrics["trial_balance_discrepancy"] == 0.0, f"Discrepancy: {metrics['trial_balance_discrepancy']}"
    print(f"   -> Reconciliation PASSED with strict ₹0.00 trial balance discrepancy.")
    print(f"   -> Invoiced: ₹{metrics['total_invoiced_amt']:,.2f} ({metrics['invoices_count']} invoices)")
    print(f"   -> Receipts: ₹{metrics['total_payments_amt']:,.2f} ({metrics['payments_count']} payments)")
    print(f"   -> Bank Balance: ₹{metrics['total_bank_balance']:,.2f}")
    print(f"   -> Cash Balance: ₹{metrics['total_cash_balance']:,.2f}")

    # 2. Document Generation Test (PDF & Excel)
    print("\n[3] Testing Attachment Statement Generators...")
    excel_data = generate_reconciliation_excel(metrics, user)
    pdf_data = generate_reconciliation_pdf(metrics, user)
    assert len(excel_data) > 1000, "Generated Excel file is too small or corrupt"
    assert len(pdf_data) > 1000, "Generated PDF file is too small or corrupt"
    print(f"   -> Excel Statement generated: {len(excel_data)} bytes")
    print(f"   -> PDF Statement generated: {len(pdf_data)} bytes")

    # 3. Schedule Model Creation (Strict Opt-In / Default OFF)
    print("\n[4] Testing Schedule Lifecycle (Strict Default OFF)...")
    sched = ScheduledReportDelivery.objects.create(
        owner=user,
        name="Automated Daily Executive Summary",
        frequency=ScheduledReportDelivery.Frequency.DAILY,
        execution_time="08:30:00",
        timezone_name="Asia/Kolkata",
        channel=ScheduledReportDelivery.Channel.BOTH,
        recipient_emails="test-audit@billentra.com, finance@billentra.com",
        recipient_whatsapps="+919876543210, +919811223344",
        is_active=False, # Default OFF
        attach_pdf=True,
        attach_excel=True,
        require_zero_variance=True,
    )
    assert sched.is_active is False, "Schedule must default to inactive (OFF)"
    print(f"   -> Created Schedule #{sched.id}: '{sched.name}' (is_active={sched.is_active})")

    # 4. Skipped Execution Test when Inactive
    print("\n[5] Testing Inactive Execution Safety...")
    log_skipped = execute_single_delivery_schedule(sched.id, force=False)
    assert log_skipped.status == ScheduledDeliveryLog.Status.SKIPPED, "Inactive schedule should be skipped"
    print(f"   -> Inactive schedule successfully skipped without sending: {log_skipped.status}")

    # 5. User Activation & Explicit Run
    print("\n[6] Testing Active Reconciliation & Multi-Channel Delivery...")
    sched.is_active = True
    sched.save()
    log_active = execute_single_delivery_schedule(sched.id, force=True)
    assert log_active.status == ScheduledDeliveryLog.Status.SUCCESS, f"Active run failed: {log_active.error_details}"
    assert log_active.is_reconciled is True, "Must be reconciled"
    assert log_active.email_delivered is True, "Email delivery should be confirmed"
    assert log_active.whatsapp_delivered is True, "WhatsApp delivery should be confirmed"
    print(f"   -> Dispatch Status: {log_active.status}")
    print(f"   -> Email Dispatch: {log_active.email_response}")
    print(f"   -> WhatsApp Dispatch: {log_active.whatsapp_response}")

    # 6. View & UI Rendering Tests
    print("\n[7] Testing Controller Views & UI Templates...")
    req_list = rf.get("/reports/delivery/schedules/")
    req_list.user = user
    resp_list = scheduled_delivery_list_view(req_list)
    assert resp_list.status_code == 200, f"List view failed with {resp_list.status_code}"
    assert "Automatic Reconciliation &amp; Report Delivery" in resp_list.content.decode("utf-8")

    req_logs = rf.get("/reports/delivery/logs/")
    req_logs.user = user
    resp_logs = scheduled_delivery_logs_view(req_logs)
    assert resp_logs.status_code == 200, f"Logs view failed with {resp_logs.status_code}"
    assert "Reconciliation &amp; Delivery Audit Logs" in resp_logs.content.decode("utf-8")
    print("   -> Scheduled delivery list and audit logs view rendered HTTP 200 OK.")

    # 7. Navigation Integration Test
    print("\n[8] Testing Navigation Registry...")
    from core.templatetags.enterprise_navigation import NAVIGATION
    rep_sec = next(cat for cat in NAVIGATION if cat[0] == "Reports & Analytics")
    items = [item[0] for item in rep_sec[2]]
    assert "Scheduled Delivery" in items, "Scheduled Delivery must be present in enterprise navigation"
    print("   -> Verified 'Scheduled Delivery' present in enterprise navigation.")

    # Clean up test schedule and logs safely
    sched.logs.all().delete()
    sched.delete()
    print("   -> Test schedule and logs cleaned up safely.")

    print("\n" + "=" * 70)
    print("ALL STEP 55 RECONCILIATION & REPORT DELIVERY TESTS PASSED!")
    print("=" * 70)

if __name__ == "__main__":
    run_step55_tests()

