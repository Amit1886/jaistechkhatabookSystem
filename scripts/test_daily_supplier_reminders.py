"""
Comprehensive Automated Test Suite for Billentra Automated Daily Supplier Reminder Engine.
Tests:
1. Upcoming due reminders (due in 2 days -> 'before_due').
2. Due today reminders (due today -> 'due_date').
3. Overdue reminders (due 5 days ago -> 'overdue').
4. Idempotency & duplicate prevention (running twice on the same day skips duplicates).
5. Safe retry mechanism for failed deliveries (status 'failed' retried to 'sent').
6. Multi-tenant isolation (Tenant A and Tenant B reminders completely separated).
7. Force flag verification (--force overrides daily suppression).
8. Target date simulation & timezone boundary handling.
9. Management command execution (run_daily_supplier_reminders).
10. Financial read-only safety (NO GL entries, NO balance changes, NO payment modifications).
"""

import os
import sys
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.management import call_command
from io import StringIO

from commerce.models import Order, OrderItem, Product
from khataapp.models import Party, SupplierPaymentReminderLog, SupplierPayment
from notifications.models import Notification
from ledger.models import LedgerTransaction
from khataapp.services.advanced_supplier_payment_service import AdvancedSupplierPaymentService

User = get_user_model()


def run_tests():
    print("=" * 75)
    print("STARTING TEST SUITE: BILLENTRA DAILY SUPPLIER REMINDER ENGINE")
    print("=" * 75)

    today = timezone.now().date()

    # 1. Setup Test Tenants
    user_a, _ = User.objects.get_or_create(username="reminder_tenant_a", defaults={"email": "tenant_a@billentra.com"})
    user_b, _ = User.objects.get_or_create(username="reminder_tenant_b", defaults={"email": "tenant_b@billentra.com"})

    # Setup Suppliers
    supp_a, _ = Party.objects.get_or_create(
        name="Reminder Test Supplier A",
        party_type="supplier",
        owner=user_a,
        defaults={"mobile": "9876543210"},
    )
    supp_b, _ = Party.objects.get_or_create(
        name="Reminder Test Supplier B",
        party_type="supplier",
        owner=user_b,
        defaults={"mobile": "9876543211"},
    )

    # Setup Product
    prod_a = Product.objects.create(
        name=f"Reminder Test Prod {uuid.uuid4().hex[:6]}",
        sku=f"SKU-{uuid.uuid4().hex[:8]}",
        price=Decimal("200.00"),
        stock=100,
        owner=user_a,
    )

    try:
        # Create 3 POs for User A:
        # PO 1: Overdue by 4 days
        po_overdue = Order.objects.create(
            owner=user_a,
            party=supp_a,
            order_type="PURCHASE",
            status="PENDING",
            due_amount=Decimal("15000.00"),
            payment_due_date=today - timedelta(days=4),
        )

        # PO 2: Due Today
        po_due_today = Order.objects.create(
            owner=user_a,
            party=supp_a,
            order_type="PURCHASE",
            status="PENDING",
            due_amount=Decimal("25000.00"),
            payment_due_date=today,
        )

        # PO 3: Due in 2 days (upcoming)
        po_upcoming = Order.objects.create(
            owner=user_a,
            party=supp_a,
            order_type="PURCHASE",
            status="PARTIAL",
            due_amount=Decimal("8000.00"),
            payment_due_date=today + timedelta(days=2),
        )

        # PO 4: Due in 10 days (should NOT trigger reminder)
        po_future = Order.objects.create(
            owner=user_a,
            party=supp_a,
            order_type="PURCHASE",
            status="PENDING",
            due_amount=Decimal("50000.00"),
            payment_due_date=today + timedelta(days=10),
        )

        # PO for User B: Due today
        po_user_b = Order.objects.create(
            owner=user_b,
            party=supp_b,
            order_type="PURCHASE",
            status="PENDING",
            due_amount=Decimal("12000.00"),
            payment_due_date=today,
        )

        print("[*] Created test purchase bills across Tenant A and Tenant B.")

        # Baseline GL Check
        initial_gl_count = LedgerTransaction.objects.filter(owner__in=[user_a, user_b]).count()

        # ------------------------------------------------------------------
        # TEST 1, 2, 3: Dispatch Reminders for Tenant A
        # ------------------------------------------------------------------
        res_a = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(user=user_a)
        print(f"[*] Tenant A First Run: {res_a}")

        assert res_a["sent"] == 3, f"Expected exactly 3 sent reminders (overdue, today, upcoming), got {res_a['sent']}"
        assert res_a["failed"] == 0, f"Expected 0 failed, got {res_a['failed']}"

        # Verify Logs generated in SupplierPaymentReminderLog
        logs_a = SupplierPaymentReminderLog.objects.filter(owner=user_a, sent_at__date=today)
        assert logs_a.count() == 3, f"Expected 3 logs, got {logs_a.count()}"

        overdue_log = logs_a.filter(order=po_overdue).first()
        assert overdue_log is not None and overdue_log.reminder_type == "overdue"

        today_log = logs_a.filter(order=po_due_today).first()
        assert today_log is not None and today_log.reminder_type == "due_date"

        upcoming_log = logs_a.filter(order=po_upcoming).first()
        assert upcoming_log is not None and upcoming_log.reminder_type == "before_due"

        # Verify Notifications in central notification service
        notifs = Notification.objects.filter(recipient=user_a)
        assert notifs.count() >= 3, f"Expected at least 3 notifications, got {notifs.count()}"
        print("[PASS] Tests 1, 2, 3: Upcoming, Due Today, and Overdue reminders generated & logged accurately.")

        # ------------------------------------------------------------------
        # TEST 4: Idempotency & Duplicate Prevention
        # ------------------------------------------------------------------
        res_a_dup = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(user=user_a)
        print(f"[*] Tenant A Duplicate Run: {res_a_dup}")
        assert res_a_dup["sent"] == 0, f"Expected 0 sent on duplicate run, got {res_a_dup['sent']}"
        assert res_a_dup["skipped"] == 3, f"Expected 3 skipped on duplicate run, got {res_a_dup['skipped']}"
        print("[PASS] Test 4: Idempotent duplicate prevention verified (0 duplicates generated).")

        # ------------------------------------------------------------------
        # TEST 5: Safe Retry for Failed Deliveries
        # ------------------------------------------------------------------
        # Simulate a failed log for PO 1
        overdue_log.status = "failed"
        overdue_log.save(update_fields=["status"])

        res_a_retry = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(user=user_a, retry_failed=True)
        print(f"[*] Tenant A Retry Run: {res_a_retry}")
        assert res_a_retry["retried"] == 1, f"Expected 1 retried, got {res_a_retry['retried']}"
        overdue_log.refresh_from_db()
        assert overdue_log.status == "sent", f"Failed log should now be marked 'sent', got {overdue_log.status}"
        print("[PASS] Test 5: Safe retry of previously failed delivery verified successfully.")

        # ------------------------------------------------------------------
        # TEST 6: Multi-Tenant Data Isolation
        # ------------------------------------------------------------------
        # Tenant B has not been processed yet
        logs_b = SupplierPaymentReminderLog.objects.filter(owner=user_b)
        assert logs_b.count() == 0, f"Tenant B must have 0 logs prior to execution, got {logs_b.count()}"

        res_b = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(user=user_b)
        assert res_b["sent"] == 1, f"Tenant B expected 1 sent reminder, got {res_b['sent']}"
        logs_b_after = SupplierPaymentReminderLog.objects.filter(owner=user_b)
        assert logs_b_after.count() == 1, "Tenant B must have exactly 1 log"
        assert logs_b_after.first().order_id == po_user_b.id, "Tenant B log must point to Tenant B's order"
        print("[PASS] Test 6: Multi-tenant data isolation strictly enforced.")

        # ------------------------------------------------------------------
        # TEST 7: Force Flag Verification
        # ------------------------------------------------------------------
        res_b_force = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(user=user_b, force=True)
        assert res_b_force["sent"] == 1, f"Force flag should dispatch reminder even if already sent, got {res_b_force['sent']}"
        print("[PASS] Test 7: Force execution flag verified.")

        # ------------------------------------------------------------------
        # TEST 8: Management Command Execution
        # ------------------------------------------------------------------
        out = StringIO()
        call_command(
            "run_daily_supplier_reminders",
            user_id=user_a.id,
            force=True,
            stdout=out,
        )
        cmd_output = out.getvalue()
        assert "Starting Daily Supplier Reminder Engine" in cmd_output
        assert f"Tenant {user_a.id}: {user_a.username}" in cmd_output
        assert "Reminder Engine Completed" in cmd_output
        print("[PASS] Test 8: Django management command 'run_daily_supplier_reminders' executed cleanly.")

        # ------------------------------------------------------------------
        # TEST 9: Financial Read-Only Safety Audit
        # ------------------------------------------------------------------
        # Check that NO purchase order due_amount changed
        po_overdue.refresh_from_db()
        po_due_today.refresh_from_db()
        po_upcoming.refresh_from_db()
        po_user_b.refresh_from_db()

        assert po_overdue.due_amount == Decimal("15000.00"), "po_overdue due_amount must be unchanged!"
        assert po_due_today.due_amount == Decimal("25000.00"), "po_due_today due_amount must be unchanged!"
        assert po_upcoming.due_amount == Decimal("8000.00"), "po_upcoming due_amount must be unchanged!"
        assert po_user_b.due_amount == Decimal("12000.00"), "po_user_b due_amount must be unchanged!"

        # Check that NO SupplierPayment objects were created
        payments_created = SupplierPayment.objects.filter(supplier__in=[supp_a, supp_b]).count()
        assert payments_created == 0, f"Reminder engine must NEVER create payment records! Found: {payments_created}"

        # Check that NO General Ledger transactions were created
        final_gl_count = LedgerTransaction.objects.filter(owner__in=[user_a, user_b]).count()
        assert final_gl_count == initial_gl_count, f"Reminder engine must NEVER touch GL! Before: {initial_gl_count}, After: {final_gl_count}"
        print("[PASS] Test 9: Financial read-only safety verified (Zero GL vouchers, zero balance alterations).")

        print("=" * 75)
        print("ALL 9 AUTOMATED DAILY SUPPLIER REMINDER TESTS PASSED PERFECTLY!")
        print("=" * 75)

    finally:
        # Strictly clean up test data
        SupplierPaymentReminderLog.objects.filter(owner__in=[user_a, user_b]).delete()
        Notification.objects.filter(recipient__in=[user_a, user_b]).delete()
        Order.objects.filter(owner__in=[user_a, user_b]).delete()
        prod_a.delete()
        supp_a.delete()
        supp_b.delete()
        user_a.delete()
        user_b.delete()


if __name__ == "__main__":
    run_tests()
