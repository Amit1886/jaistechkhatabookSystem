"""
reports/management/commands/run_business_intelligence_alerts.py
==============================================================
Management command to run the Billentra Business Automation & Alert Engine.
Designed for Windows Task Scheduler, Linux crontab, or Celery beat.
Safe, idempotent, error-isolated, and retry-friendly.
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from reports.services.business_automation_engine import run_all_business_evaluators

User = get_user_model()


class Command(BaseCommand):
    help = "Run the Billentra Business Automation, Alerts & Decision Support Engine."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Evaluate business rules without persisting notifications.",
        )
        parser.add_argument(
            "--user-id",
            type=int,
            help="Run evaluators exclusively for a specific user ID.",
        )

    def handle(self, *args, **options):
        dry_run = options.get("dry_run", False)
        target_user_id = options.get("user_id")

        self.stdout.write(self.style.NOTICE(f"[{timezone.now():%Y-%m-%d %H:%M:%S}] Starting Business Automation & Alert Engine..."))

        users_qs = User.objects.filter(is_active=True)
        if target_user_id:
            users_qs = users_qs.filter(id=target_user_id)
        else:
            # Default to active merchants / superusers
            users_qs = users_qs.filter(is_staff=True) | users_qs.filter(is_superuser=True)
            users_qs = users_qs.distinct()

        total_users = users_qs.count()
        self.stdout.write(f"Targeting {total_users} active merchant / manager accounts.")

        success_count = 0
        error_count = 0

        for user in users_qs:
            try:
                self.stdout.write(f"Evaluating business rules for user: {user.username} (ID: {user.id})...")
                res = run_all_business_evaluators(user, notify=not dry_run)
                
                # Report summary
                low_stock_len = len(res.get("low_stock", [])) if isinstance(res.get("low_stock"), list) else 0
                discrepancies = len(res.get("pos_discrepancies", [])) if isinstance(res.get("pos_discrepancies"), list) else 0
                recs = len(res.get("recommendations", [])) if isinstance(res.get("recommendations"), list) else 0
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  -> Done for {user.username}: {low_stock_len} low stock items, {discrepancies} shift variances, {recs} recommendations."
                    )
                )
                success_count += 1
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"  -> Error evaluating for {user.username}: {e}"))
                error_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"[{timezone.now():%Y-%m-%d %H:%M:%S}] Engine run complete. Success: {success_count}, Errors: {error_count}."
            )
        )

