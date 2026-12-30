from django.core.management.base import BaseCommand

from printer_config.models import PrintDocumentType, PrintTemplate
from printer_config.services.estimate_templates import ESTIMATE_DESIGNS, build_estimate_html


class Command(BaseCommand):
    help = "Idempotently seed 10 distinct A4 Estimate/Quotation templates."

    def handle(self, *args, **options):
        inserted = 0
        skipped = 0
        for spec in ESTIMATE_DESIGNS:
            est_slug = f"{spec['slug']}-estimate"
            if PrintTemplate.objects.filter(slug=est_slug).exists():
                skipped += 1
                continue
            PrintTemplate.objects.create(
                name=spec["name"],
                slug=est_slug,
                document_type=PrintDocumentType.ESTIMATE,
                html_template=build_estimate_html(spec),
                css_template=f".{spec['layout_class']} {{ --studio-primary: {spec['color']}; }}",
                json_config={
                    "design_family": spec["family"],
                    "description": spec["description"],
                    "paper_sizes": ["A4"],
                    "studio": {"primary_color": spec["color"], "locale": "en-IN", "options": {}},
                },
                is_active=True,
                is_admin_approved=True,
            )
            inserted += 1
        self.stdout.write(f"SEED_ESTIMATES: inserted={inserted}, skipped={skipped}")
