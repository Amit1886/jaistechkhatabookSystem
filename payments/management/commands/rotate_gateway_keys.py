import secrets
from django.core.management.base import BaseCommand
from django.db import transaction
from payments.models import TenantPaymentGatewayConfig
from payments.services.crypto import (
    get_fernet_engine,
    rotate_credential_token,
    decrypt_gateway_credentials,
    GatewayDecryptionError
)


class Command(BaseCommand):
    help = "Safely rotates encrypted payment gateway credentials using MultiFernet."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate key rotation without committing changes to the database.",
        )

    def handle(self, *args, **options):
        dry_run = options.get("dry_run", False)
        self.stdout.write(self.style.NOTICE(f"Starting payment gateway key rotation (dry_run={dry_run})..."))

        configs = TenantPaymentGatewayConfig.objects.all()
        total = configs.count()
        rotated_count = 0
        error_count = 0

        with transaction.atomic():
            for cfg in configs:
                if not cfg.encrypted_credentials:
                    continue

                try:
                    was_rotated, new_token = rotate_credential_token(cfg.encrypted_credentials)
                    if was_rotated:
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Rotated credentials for Tenant {cfg.tenant_id} | Provider {cfg.provider} ({cfg.environment})"
                            )
                        )
                        if not dry_run:
                            cfg.encrypted_credentials = new_token
                            cfg.save(update_fields=["encrypted_credentials", "updated_at"])
                        rotated_count += 1
                except GatewayDecryptionError as exc:
                    self.stdout.write(
                        self.style.ERROR(
                            f"FAILED to rotate credentials for Tenant {cfg.tenant_id} | Provider {cfg.provider} ({cfg.environment}): {exc}"
                        )
                    )
                    error_count += 1

            if dry_run:
                self.stdout.write(self.style.WARNING("Dry-run complete. No database changes were saved."))
            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Key rotation complete. Successfully rotated: {rotated_count}/{total} configs. Errors: {error_count}."
                    )
                )

