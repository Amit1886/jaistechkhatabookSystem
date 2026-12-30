from django.core.management.base import BaseCommand

from printer_config.services.document_registry import DocumentRegistry


class Command(BaseCommand):
    help = "Audit registered Universal Document Platform providers and integration status."

    def handle(self, *args, **options):
        providers = DocumentRegistry.all_providers()
        integrated = [p for p in providers if p.integrated_with_resolver]
        pending = [p for p in providers if not p.integrated_with_resolver]

        self.stdout.write(f"REGISTERED_PROVIDERS={len(providers)}")
        self.stdout.write(f"INTEGRATED_WITH_RESOLVER={len(integrated)}")
        self.stdout.write(f"PENDING_INTEGRATION={len(pending)}")
        for p in providers:
            status = "INTEGRATED" if p.integrated_with_resolver else "PENDING"
            self.stdout.write(f" - {p.provider_id} [{p.document_category}] -> {status} ({','.join(p.supported_formats)})")
