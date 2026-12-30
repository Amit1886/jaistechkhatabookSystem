import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from decimal import Decimal
from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog, ReconciliationException, ReconciliationApproval
from reports.services.scheduled_delivery_service import (
    perform_full_accounting_reconciliation,
    execute_single_delivery_schedule,
    generate_reconciliation_pdf,
    generate_reconciliation_excel,
)

User = get_user_model()

def test_step55():
    print("======================================================================")
    print("STEP 55 GLOBAL INTELLIGENT RECONCILIATION & SCHEDULER VERIFICATION")
    print("======================================================================")
    user = User.objects.filter(is_superuser=True).first()
    if not user:
        user = User.objects.first()
    print(f"[TEST USER]: {user.username} (ID: {user.id})")

    # 1. Test live reconciliation engine
    metrics = perform_full_accounting_reconciliation(user)
    print(f"Reconciliation Status: {metrics['is_reconciled']}")
    print(f"Invoices: {metrics['invoices_count']} | Payments: {metrics['payments_count']}")
    print(f"TB Debit: {metrics['trial_balance_debit']} | TB Credit: {metrics['trial_balance_credit']} | Discrepancy: {metrics['trial_balance_discrepancy']}")
    assert metrics['is_reconciled'] is True, "Trial balance should be reconciled with zero variance"

    # 2. Test PDF & Excel generation
    pdf_bytes = generate_reconciliation_pdf(metrics, user)
    excel_bytes = generate_reconciliation_excel(metrics, user)
    print(f"PDF Generated Size: {len(pdf_bytes)} bytes (starts with: {pdf_bytes[:4]})")
    print(f"Excel Generated Size: {len(excel_bytes)} bytes")
    assert pdf_bytes.startswith(b"%PDF"), "PDF must start with %PDF header"
    assert len(excel_bytes) > 1000, "Excel output must contain valid workbook bytes"

    # 3. Test Schedule Creation with Presets & Policy Mode
    sched, created = ScheduledReportDelivery.objects.get_or_create(
        owner=user,
        name="Step 55 Test Schedule",
        defaults={
            "preset_type": ScheduledReportDelivery.PresetType.ENTERPRISE,
            "policy_mode": ScheduledReportDelivery.PolicyMode.MANDATORY,
            "frequency": ScheduledReportDelivery.Frequency.DAILY,
            "channel": ScheduledReportDelivery.Channel.ALL,
            "recipient_emails": "audit@billentra.com",
            "recipient_whatsapps": "+919999999999",
            "recipient_sms": "+919999999999",
            "is_active": True,
            "require_zero_variance": True,
        }
    )
    print(f"Created/Found Schedule: {sched.name} [Policy: {sched.policy_mode}, Preset: {sched.preset_type}]")

    # 4. Execute Schedule and check Log creation
    log = execute_single_delivery_schedule(sched.id, force=True)
    print(f"Execution Log #{log.id} -> Status: {log.status}, Reconciled: {log.is_reconciled}, Variance: {log.variance_amount}")
    assert log.is_reconciled is True, "Execution should confirm zero variance"

    # 5. Test Exception Center & Approval Center Creation
    exc = ReconciliationException.objects.create(
        schedule=sched,
        delivery_log=log,
        exception_type="test_mock_discrepancy",
        severity=ReconciliationException.Severity.LOW,
        discrepancy_amount=Decimal("0.00"),
        description="Automated Step 55 verification test exception",
        status=ReconciliationException.Status.OPEN,
        assigned_to=user,
    )
    print(f"Created Test Exception: #{exc.id} [{exc.status}, Severity: {exc.severity}]")

    appr = ReconciliationApproval.objects.create(
        exception=exc,
        schedule=sched,
        requested_by=user,
        action_type="test_audit_signoff",
        status=ReconciliationApproval.Status.PENDING,
        justification="Step 55 automated governance verification",
    )
    print(f"Created Test Approval: #{appr.id} [{appr.status}]")

    # Clean up test exception & approval to keep database clean
    appr.delete()
    exc.delete()
    print("Test exception & approval cleaned up successfully.")

    print("\n[ALL STEP 55 RECONCILIATION & SCHEDULER ENGINE TESTS PASSED!]")

if __name__ == "__main__":
    test_step55()
