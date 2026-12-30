"""Factory for the 12 Purchase & Supplier master DesignTemplate configurations."""

PURCHASE_SUPPLIER_CATEGORIES = {
    "erp-purchase-order": {
        "title": "PURCHASE ORDER",
        "party_label": "Supplier",
        "ref_label": "Expected Delivery: {{document.expected_date}}",
        "columns": "Product | Qty | Rate | Tax | Amount",
        "show_tax": True,
        "show_paid_due": False,
    },
    "erp-purchase-bill": {
        "title": "PURCHASE BILL",
        "party_label": "Supplier",
        "ref_label": "Supplier Inv: {{document.supplier_ref}} | Due: {{document.due_date}}",
        "columns": "Item | Qty | Rate | Discount | Tax | Amount",
        "show_tax": True,
        "show_paid_due": True,
    },
    "erp-purchase-voucher": {
        "title": "PURCHASE VOUCHER",
        "party_label": "Supplier",
        "ref_label": "Payment Ref: {{document.reference}}",
        "columns": "Particulars | Qty | Rate | Amount",
        "show_tax": True,
        "show_paid_due": True,
    },
    "erp-purchase-return": {
        "title": "PURCHASE RETURN",
        "party_label": "Supplier",
        "ref_label": "Orig Bill: {{document.original_ref}} | Reason: {{document.reason}}",
        "columns": "Item | Returned Qty | Rate | Tax | Adjustment",
        "show_tax": True,
        "show_paid_due": False,
    },
    "erp-supplier-receipt": {
        "title": "SUPPLIER RECEIPT",
        "party_label": "Paid To (Supplier)",
        "ref_label": "Mode: {{document.payment_mode}} | Ref: {{document.reference}}",
        "columns": "Bill Ref | Date | Paid Amount | Balance",
        "show_tax": False,
        "show_paid_due": True,
    },
    "erp-supplier-statement": {
        "title": "SUPPLIER STATEMENT",
        "party_label": "Supplier",
        "ref_label": "Period: {{document.period}} | Opening: {{totals.opening_balance}}",
        "columns": "Date | Reference | Debit | Credit | Running Balance",
        "show_tax": False,
        "show_paid_due": True,
    },
}


def build_purchase_supplier_config(category: str, variant: str) -> dict:
    """Return a complete, visually distinct A4 scene config for Classic or Modern."""
    spec = PURCHASE_SUPPLIER_CATEGORIES[category]
    is_modern = variant.lower() == "modern"
    accent = "#0f766e" if is_modern else "#1e293b"
    header_bg = "#f0fdfa" if is_modern else "#f8fafc"
    elements = [
        {"element_type": "shape", "x": 0, "y": 0, "width": 794, "height": 120, "z_index": 1, "content": "", "style": {"background_color": header_bg, "border_radius": 0}},
        {"element_type": "image", "x": 36, "y": 24, "width": 72, "height": 72, "z_index": 2, "content": "{{company.logo_url}}", "style": {"fit": "contain"}},
        {"element_type": "text", "x": 124, "y": 26, "width": 320, "height": 28, "z_index": 3, "content": "{{company.name}}", "style": {"font_size": 20, "font_weight": "700", "color": accent}},
        {"element_type": "text", "x": 124, "y": 56, "width": 320, "height": 40, "z_index": 3, "content": "{{company.address}} | GSTIN: {{company.gstin}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 460, "y": 26, "width": 298, "height": 32, "z_index": 3, "content": spec["title"], "style": {"font_size": 22, "font_weight": "700", "color": accent, "text_align": "right"}},
        {"element_type": "text", "x": 460, "y": 62, "width": 298, "height": 40, "z_index": 3, "content": "No: {{document.number}} | Date: {{document.date}}", "style": {"font_size": 12, "color": "#334155", "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 140, "width": 350, "height": 70, "z_index": 4, "content": f"{spec['party_label']}:\n{{{{party.name}}}}\n{{{{party.address}}}}\nGSTIN: {{{{party.gstin}}}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 410, "y": 140, "width": 348, "height": 70, "z_index": 4, "content": f"{spec['ref_label']}\nStatus: {{{{document.status}}}}", "style": {"font_size": 12, "color": "#334155", "text_align": "right" if is_modern else "left"}},
        {"element_type": "shape", "x": 36, "y": 230, "width": 722, "height": 34, "z_index": 5, "content": "", "style": {"background_color": accent, "border_radius": 4 if is_modern else 0}},
        {"element_type": "text", "x": 46, "y": 238, "width": 702, "height": 20, "z_index": 6, "content": spec["columns"], "style": {"font_size": 12, "font_weight": "700", "color": "#ffffff"}},
        {"element_type": "text", "x": 36, "y": 272, "width": 722, "height": 320, "z_index": 6, "content": "{{items_table}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 460, "y": 620, "width": 298, "height": 90, "z_index": 7, "content": "Subtotal: {{totals.subtotal}}\nDiscount: {{totals.discount}}" + ("\nTax: {{totals.tax}}" if spec["show_tax"] else "") + "\nNet Total: {{totals.grand_total}}", "style": {"font_size": 13, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 620, "width": 400, "height": 60, "z_index": 7, "content": "Amount in Words:\n{{totals.amount_in_words}}", "style": {"font_size": 11, "color": "#334155"}},
        {"element_type": "text", "x": 36, "y": 740, "width": 440, "height": 80, "z_index": 8, "content": "Notes & Terms:\n{{document.terms}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 520, "y": 760, "width": 238, "height": 60, "z_index": 8, "content": "For {{company.name}}\n\nAuthorized Signatory", "style": {"font_size": 11, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
    ]
    if spec["show_paid_due"]:
        elements.append({"element_type": "text", "x": 460, "y": 712, "width": 298, "height": 26, "z_index": 7, "content": "Paid: {{totals.paid}} | Balance: {{totals.due}}", "style": {"font_size": 11, "color": "#334155", "text_align": "right"}})
    return {
        "schema": "jaistech.studio.scene.v1",
        "project": {"width": 794, "height": 1123, "background_color": "#FFFFFF", "metadata": {"paper_size": "A4", "variant": variant}},
        "pages": [],
        "elements": elements,
    }
