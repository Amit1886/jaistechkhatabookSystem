"""
khataapp/management/commands/run_daily_supplier_reminders.py
============================================================
Django Management Command: run_daily_supplier_reminders
Daily automated supplier payment reminder engine for Billentra.
Compatible with:
- Windows Task Scheduler (via python manage.py or batch script)
- Linux crontab / systemd timers
- Celery beat or any external worker
- Desktop mode (CLI/subprocess trigger)

Features:
- Multi-tenant tenant-by-tenant processing with strict data isolation
- Upcoming (3 days prior), Due Today, and Overdue reminders
- Reuses NotificationService & SupplierPaymentReminderLog
- Idempotent duplicate prevention (once per day per PO status)
- Safe auto-retry of previous failed deliveries
- Concurrency protection via file-lock / atomic execution
- Configurable target date, timezone parsing, and user filtering
- Read-only on accounting/balances (NO ledger entries, NO payment modifications)
"""

import os
import sys
import tempfile
from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.dateparse import parse_date
from khataapp.services.advanced_supplier_payment_service import AdvancedSupplierPaymentService

User = get_user_model()


class Command(BaseCommand):
    help = "Run the Billentra Automated Daily Supplier Payment Reminder Engine."

    def add_arguments(self, parser):
        parser.add_argument(
            "--user-id",
            type=int,
            default=None,
            help="Run reminders specifically for a single tenant/user ID.",
        )
        parser.add_argument(
            "--date",
            type=str,
            default=None,
            help="Simulate execution for a specific target date (YYYY-MM-DD).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force reminder dispatch even if already logged today.",
        )
        parser.add_argument(
            "--no-retry",
            action="store_true",
            help="Disable automatic retry of previously failed reminder deliveries.",
        )
        parser.add_argument(
            "--channel",
            type=str,
            default="in_app",
            help="Comma-separated delivery channels (in_app, email, sms, whatsapp). Default: in_app.",
        )

    def handle(self, *args, **options):
        user_id = options.get("user_id")
        date_str = options.get("date")
        force = options.get("force", False)
        retry_failed = not options.get("no_retry", False)
        channels = [c.strip() for c in options.get("channel", "in_app").split(",") if c.strip()]

        target_date = parse_date(date_str) if date_str else timezone.now().date()
        start_time = timezone.now()

        self.stdout.write(
            self.style.NOTICE(
                f"[{start_time:%Y-%m-%d %H:%M:%S}] Starting Daily Supplier Reminder Engine (Target Date: {target_date})..."
            )
        )

        # Concurrency protection using lockfile
        lock_file_path = os.path.join(tempfile.gettempdir(), f"billentra_supplier_reminders_{target_date.strftime('%Y%m%d')}.lock")
        if not force and os.path.exists(lock_file_path):
            # Check if locked within the last 15 minutes
            mtime = os.path.getmtime(lock_file_path)
            if (timezone.now().timestamp() - mtime) < 900:
                self.stdout.write(
                    self.style.WARNING(
                        f"Lockfile detected ({lock_file_path}). Another reminder process is running or ran recently. Exiting."
                    )
                )
                return

        # Write lockfile
        try:
            with open(lock_file_path, "w") as lf:
                lf.write(f"PID: {os.getpid()} Time: {start_time.isoformat()}")
        except Exception:
            pass

        try:
            # Query active tenants
            if user_id:
                tenants_qs = User.objects.filter(id=user_id, is_active=True)
            else:
                tenants_qs = User.objects.filter(is_active=True)

            total_tenants = tenants_qs.count()
            self.stdout.write(f"Processing reminders across {total_tenants} tenant(s)...")

            total_sent = 0
            total_skipped = 0
            total_failed = 0
            total_retried = 0

            for tenant in tenants_qs:
                try:
                    res = AdvancedSupplierPaymentService.dispatch_due_payment_reminders(
                        user=tenant,
                        target_date=target_date,
                        force=force,
                        retry_failed=retry_failed,
                        channels=channels,
                    )
                    sent = res.get("sent", 0)
                    skipped = res.get("skipped", 0)
                    failed = res.get("failed", 0)
                    retried = res.get("retried", 0)

                    total_sent += sent
                    total_skipped += skipped
                    total_failed += failed
                    total_retried += retried

                    if sent > 0 or failed > 0 or retried > 0:
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"  [Tenant {tenant.id}: {tenant.username}] Sent: {sent}, Retried: {retried}, Failed: {failed}, Skipped: {skipped}"
                            )
                        )
                except Exception as tenant_exc:
                    self.stdout.write(
                        self.style.ERROR(
                            f"  [Tenant {tenant.id}: {tenant.username}] Failed processing reminders: {tenant_exc}"
                        )
                    )

            duration = (timezone.now() - start_time).total_seconds()
            self.stdout.write(
                self.style.SUCCESS(
                    f"[{timezone.now():%Y-%m-%d %H:%M:%S}] Reminder Engine Completed in {duration:.2f}s | "
                    f"Total Sent: {total_sent}, Retried: {total_retried}, Skipped: {total_skipped}, Failed: {total_failed}."
                )
            )
        finally:
            # Clean up lockfile
            try:
                if os.path.exists(lock_file_path):
                    os.remove(lock_file_path)
            except Exception:
                pass
