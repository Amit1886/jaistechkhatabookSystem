from django.core.management.base import BaseCommand

from printer_config.models import PrintDocumentType, PrintTemplate

DESIGN_FAMILIES = [
    ("modern", "Modern", "free", "#4953CF", "Clean SaaS layout with crisp indigo header", "display:flex;justify-content:space-between;border-bottom:3px solid #4953CF;padding-bottom:12px;", "<th>Item</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Tax</th><th>Amount</th>"),
    ("classic", "Classic", "free", "#1E293B", "Traditional bordered business layout", "text-align:center;border:2px solid #1E293B;padding:10px;", "<th>Item</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th>"),
    ("minimal", "Minimal", "free", "#334155", "Whitespace-first ultra-clean typography", "display:flex;justify-content:space-between;border-bottom:1px solid #cbd5e1;padding-bottom:14px;", "<th>Description</th><th>Qty</th><th>Rate</th><th>Total</th>"),
    ("grid", "Grid", "free", "#0F766E", "Structured boxed grid for itemized clarity", "display:grid;grid-template-columns:1fr 1fr;gap:12px;border:1px solid #0F766E;padding:12px;", "<th>SKU</th><th>Item</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Amount</th>"),
    ("fresh", "Fresh", "free", "#059669", "Soft emerald accents for modern retail", "border-left:6px solid #059669;padding-left:12px;display:flex;justify-content:space-between;", "<th>Product</th><th>Qty</th><th>Disc</th><th>GST</th><th>Net</th>"),
    ("banner", "Banner", "premium", "#1D4ED8", "Full-bleed top brand banner", "background:#1D4ED8;color:#fff;padding:16px;border-radius:8px;display:flex;justify-content:space-between;", "<th>Item</th><th>HSN/SAC</th><th>Qty</th><th>Rate</th><th>Amount</th>"),
    ("photo", "Photo", "premium", "#7C3AED", "Visual product & brand showcase header", "background:#F5F3FF;border-bottom:3px solid #7C3AED;padding:14px;display:flex;justify-content:space-between;", "<th>Image/SKU</th><th>Item</th><th>Qty</th><th>Rate</th><th>Total</th>"),
    ("ledger", "Ledger", "free", "#0F172A", "Accounting-grade ruled ledger rows", "border-top:3px solid #0F172A;border-bottom:1px solid #0F172A;padding:10px 0;display:flex;justify-content:space-between;", "<th>Date</th><th>Particulars</th><th>Debit</th><th>Credit</th><th>Balance</th>"),
    ("bold", "Bold", "premium", "#B91C1C", "High-contrast statement header", "background:#991B1B;color:#fff;padding:16px;display:flex;justify-content:space-between;", "<th>Item</th><th>Qty</th><th>Rate</th><th>Tax</th><th>Total</th>"),
    ("elegant", "Elegant", "premium", "#4338CA", "Refined serif/sans executive pairing", "display:flex;justify-content:space-between;border-bottom:2px double #4338CA;padding-bottom:12px;", "<th>Service/Item</th><th>Qty</th><th>Rate</th><th>Amount</th>"),
    ("compact", "Compact", "free", "#475569", "Dense single-page fit for long item lists", "display:flex;justify-content:space-between;border-bottom:2px solid #475569;padding-bottom:6px;font-size:12px;", "<th>Item</th><th>Qty</th><th>Rate</th><th>Amt</th>"),
    ("traditional", "Traditional", "free", "#78350F", "Classic Indian GST/vyapar bill format", "text-align:center;border-top:4px double #78350F;border-bottom:4px double #78350F;padding:8px;", "<th>HSN</th><th>Item</th><th>Qty</th><th>Unit</th><th>Rate</th><th>GST</th><th>Total</th>"),
    ("shop-bill", "Shop Bill", "free", "#0369A1", "Fast counter & thermal-friendly receipt", "text-align:center;border-bottom:1px dashed #0369A1;padding-bottom:8px;max-width:320px;margin:0 auto;", "<th>Item</th><th>Qty</th><th>Amt</th>"),
    ("wholesale", "Wholesale", "premium", "#1E40AF", "Bulk B2B & distributor column layout", "background:#EFF6FF;border:1px solid #BFDBFE;padding:12px;display:flex;justify-content:space-between;", "<th>SKU</th><th>HSN</th><th>Bulk Qty</th><th>Unit</th><th>Rate</th><th>Tax%</th><th>Total</th>"),
    ("black-white", "Black & White", "free", "#111827", "High-contrast monochrome laser print", "display:flex;justify-content:space-between;border-bottom:3px solid #111827;padding-bottom:8px;", "<th>Item</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Amount</th>"),
]

CATEGORY_DEFAULTS = [
    (PrintDocumentType.INVOICE, "Invoice", ["A4", "A5", "Letter"]),
    (PrintDocumentType.RECEIPT, "Receipt", ["A4", "Thermal 80mm", "Thermal 58mm"]),
    (PrintDocumentType.ORDER_SLIP, "Order Slip", ["A4", "A5"]),
    (PrintDocumentType.PURCHASE_BILL, "Purchase Bill", ["A4", "Letter"]),
    (PrintDocumentType.SALES_BILL, "Sales Bill", ["A4", "A5"]),
    (PrintDocumentType.DELIVERY_CHALLAN, "Delivery Challan", ["A4", "A5"]),
    (PrintDocumentType.PAYMENT_RECEIPT, "Payment Receipt", ["A4", "A5"]),
    (PrintDocumentType.CREDIT_NOTE, "Credit Note", ["A4"]),
    (PrintDocumentType.DEBIT_NOTE, "Debit Note", ["A4"]),
    (PrintDocumentType.REPORT_LAYOUT, "Report Print Layout", ["A4", "Letter", "A3"]),
]


def _build_family_html(doc_label: str, fam_slug: str, fam_name: str, color: str, header_css: str, table_cols: str) -> str:
    page_css = "@page { size: 80mm auto; margin: 3mm; }" if fam_slug == "shop-bill" else "@page { size: A4; margin: 12mm; }"
    return (
        f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<style>{page_css} body{{font-family:Inter,sans-serif;color:#0f172a;margin:0;padding:16px;}}"
        f".tpl-{fam_slug}{{--studio-primary:{color};max-width:794px;margin:0 auto;}}"
        f"table{{width:100%;border-collapse:collapse;margin:12px 0;font-size:12px;}}"
        f"th{{background:{color};color:#fff;padding:7px;text-align:left;}}"
        f"td{{padding:7px;border-bottom:1px solid #e2e8f0;}}</style></head><body>"
        f"<div class='tpl-{fam_slug}'>"
        f"<div style='{header_css}'>"
        f"<div><strong style='font-size:16px;'>{{{{ company.name|default:'JaisTech Business Solutions (Demo)' }}}}</strong><br>"
        f"<span style='font-size:11px;'>GSTIN: {{{{ company.gstin|default:'27AABCU9603R1ZM' }}}}</span></div>"
        f"<div style='text-align:right;'><strong>{{{{ document_title|default:'{doc_label}' }}}} — {fam_name}</strong><br>"
        f"<span style='font-size:11px;'>No: {{{{ document_number|default:'DEMO-001' }}}} | Date: {{{{ document_date|default:'-' }}}}</span></div></div>"
        f"<div style='margin:10px 0;font-size:12px;'><strong>Party:</strong> {{{{ party.name|default:'Demo Customer Enterprises' }}}}</div>"
        f"<table><thead><tr>{table_cols}</tr></thead>"
        f"<tbody><tr><td>Sample Item</td><td colspan='6' style='text-align:right;'>{{% if total_amount is not None and total_amount != \"\" %}}{{{{ total_amount }}}}{{% else %}}0.00{{% endif %}}</td></tr></tbody></table>"
        f"<div style='text-align:right;font-weight:700;font-size:14px;border-top:2px solid {color};padding-top:8px;'>"
        f"Total: {{% if total_amount is not None and total_amount != \"\" %}}{{{{ total_amount }}}}{{% else %}}0.00{{% endif %}}</div>"
        f"<div style='margin-top:16px;font-size:11px;color:#64748b;display:flex;justify-content:space-between;'>"
        f"<span>Terms &amp; Conditions apply.</span><span>Authorized Signatory</span></div>"
        f"</div></body></html>"
    )


class Command(BaseCommand):
    help = "Idempotently seed or upgrade the 15-family Universal Document Template Library."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report changes without writing to DB.")
        parser.add_argument("--update-existing", action="store_true", help="Upgrade existing global templates in-place preserving IDs.")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        update_existing = options["update_existing"]
        inserted = 0
        updated = 0
        skipped = 0

        for doc_type, doc_label, paper_sizes in CATEGORY_DEFAULTS:
            for fam_slug, fam_name, tier, color, desc, header_css, table_cols in DESIGN_FAMILIES:
                slug = f"billentra-{doc_type}-{fam_slug}"
                existing = PrintTemplate.objects.filter(slug=slug).first()
                html = _build_family_html(doc_label, fam_slug, fam_name, color, header_css, table_cols)
                if existing is not None:
                    if update_existing and existing.created_by_id is None and not dry_run:
                        existing.html_template = html
                        existing.css_template = f".tpl-{fam_slug} {{ --studio-primary: {color}; }}"
                        existing.save(update_fields=["html_template", "css_template"])
                        updated += 1
                    else:
                        skipped += 1
                    continue
                if not dry_run:
                    PrintTemplate.objects.create(
                        name=f"{fam_name} {doc_label}",
                        slug=slug,
                        document_type=doc_type,
                        html_template=html,
                        css_template=f".tpl-{fam_slug} {{ --studio-primary: {color}; }}",
                        json_config={
                            "design_family": fam_name,
                            "description": desc,
                            "access_tier": tier,
                            "paper_sizes": paper_sizes,
                            "studio": {"primary_color": color, "locale": "en-IN", "options": {}},
                        },
                        is_active=True,
                        is_default=(fam_slug == "modern"),
                        is_admin_approved=True,
                    )
                inserted += 1

        mode = "DRY-RUN" if dry_run else "APPLIED"
        self.stdout.write(f"SEED_TEMPLATES [{mode}]: inserted={inserted}, updated={updated}, skipped={skipped}")
