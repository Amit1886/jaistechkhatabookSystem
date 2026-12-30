import os
from django.conf import settings
from django.core.management.base import BaseCommand
from django.urls import get_resolver

from printer_config.services.document_registry import DocumentRegistry


class Command(BaseCommand):
    help = "Exhaustive ERP-wide page, route, template, and document-provider coverage audit."

    def handle(self, *args, **options):
        resolver = get_resolver()
        total_patterns = 0
        named_routes = 0
        report_routes = 0
        ledger_routes = 0
        agent_routes = 0
        seller_routes = 0

        def walk(patterns):
            nonlocal total_patterns, named_routes, report_routes, ledger_routes, agent_routes, seller_routes
            for p in patterns:
                if hasattr(p, "url_patterns"):
                    walk(p.url_patterns)
                else:
                    total_patterns += 1
                    name = (getattr(p, "name", None) or "").lower()
                    route_str = str(getattr(p, "pattern", "")).lower()
                    if name:
                        named_routes += 1
                    if "report" in name or "report" in route_str:
                        report_routes += 1
                    if "ledger" in name or "ledger" in route_str:
                        ledger_routes += 1
                    if "agent" in name or "agent" in route_str:
                        agent_routes += 1
                    if "seller" in name or "seller" in route_str:
                        seller_routes += 1

        walk(resolver.url_patterns)

        html_count = 0
        for root, dirs, files in os.walk(settings.BASE_DIR):
            dirs[:] = [d for d in dirs if d not in {".venv", "node_modules", ".git", "archive", "__pycache__"}]
            html_count += sum(1 for f in files if f.endswith(".html"))

        providers = DocumentRegistry.all_providers()
        integrated = [p for p in providers if p.integrated_with_resolver]

        self.stdout.write(f"INSTALLED_APPS={len(settings.INSTALLED_APPS)}")
        self.stdout.write(f"TOTAL_URL_PATTERNS={total_patterns}")
        self.stdout.write(f"NAMED_ROUTES={named_routes}")
        self.stdout.write(f"HTML_TEMPLATES={html_count}")
        self.stdout.write(f"REPORT_ROUTES={report_routes}")
        self.stdout.write(f"LEDGER_ROUTES={ledger_routes}")
        self.stdout.write(f"AGENT_ROUTES={agent_routes}")
        self.stdout.write(f"SELLER_ROUTES={seller_routes}")
        self.stdout.write(f"REGISTERED_PROVIDERS={len(providers)}")
        self.stdout.write(f"INTEGRATED_PROVIDERS={len(integrated)}")
