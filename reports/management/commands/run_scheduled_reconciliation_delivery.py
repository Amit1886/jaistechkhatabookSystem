"""
Django Management Command: run_scheduled_reconciliation_delivery
Production background task runner for Step 55 & Step 56.
Executes active daily, weekly, and monthly accounting reconciliation deliveries.
Equipped with atomic row locking, idempotency check, timezone conversion,
and error handling.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from reports.models import ScheduledReportDelivery
from reports.services.scheduled_delivery_service import (
    execute_single_delivery_schedule,
    is_schedule_due_for_execution,
)


class Command(BaseCommand):
    help = "Executes due scheduled accounting reconciliations and report deliveries"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force execute all active schedules regardless of due time window",
        )
        parser.add_argument(
            "--schedule-id",
            type=int,
            default=None,
            help="Execute only a specific schedule ID",
        )

    def handle(self, *args, **options):
        force = options.get("force", False)
        specific_id = options.get("schedule_id")

        now = timezone.now()
        self.stdout.write(f"[{now.isoformat()}] Checking scheduled report deliveries...")

        qs = ScheduledReportDelivery.objects.filter(is_active=True).select_related("owner")
        if specific_id:
            qs = qs.filter(id=specific_id)

        active_count = qs.count()
        self.stdout.write(f"Found {active_count} active delivery schedule(s).")

        executed_count = 0
        skipped_count = 0
        failed_count = 0

        for sched in qs:
            is_due, reason = is_schedule_due_for_execution(sched, now=now)
            if force or is_due:
                self.stdout.write(f"Executing schedule #{sched.id}: '{sched.name}' (Due: {is_due}, Reason: {reason})...")
                log = execute_single_delivery_schedule(sched.id, force=force)
                if log.status == "success":
                    self.stdout.write(self.style.SUCCESS(f"  [SUCCESS] Schedule #{sched.id} completed. Reconciled={log.is_reconciled}"))
                    executed_count += 1
                elif log.status == "skipped":
                    self.stdout.write(self.style.WARNING(f"  [SKIPPED] Schedule #{sched.id} skipped ({log.error_details})"))
                    skipped_count += 1
                else:
                    self.stdout.write(self.style.ERROR(f"  [FAILED] Schedule #{sched.id} failed ({log.status}): {log.error_details}"))
                    failed_count += 1
            else:
                skipped_count += 1

        self.stdout.write(f"Execution complete. Executed: {executed_count}, Skipped: {skipped_count}, Failed: {failed_count}")

