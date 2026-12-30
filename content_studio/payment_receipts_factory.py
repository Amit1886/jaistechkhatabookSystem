"""Factory for the 12 Payment & Receipts master DesignTemplate configurations."""

PAYMENT_RECEIPTS_CATEGORIES = {
    "erp-customer-receipt": {
        "title": "CUSTOMER RECEIPT",
        "party_label": "Received From (Customer)",
        "ref_label": "Mode: {{document.payment_mode}} | Ref: {{document.reference}}",
        "columns": "Invoice Ref | Date | Amount Received | Balance",
    },
    "erp-payment-receipt": {
        "title": "PAYMENT RECEIPT",
        "party_label": "Party",
        "ref_label": "Mode: {{document.payment_mode}} | Ref: {{document.reference}}",
        "columns": "Document Ref | Date | Paid Amount | Status",
    },
    "erp-receipt-voucher": {
        "title": "RECEIPT VOUCHER",
        "party_label": "Received From",
        "ref_label": "Account: {{document.account}} | Ref: {{document.reference}}",
        "columns": "Account / Particulars | Narration | Credit Amount",
    },
    "erp-payment-voucher": {
        "title": "PAYMENT VOUCHER",
        "party_label": "Paid To",
        "ref_label": "Account: {{document.account}} | Ref: {{document.reference}}",
        "columns": "Account / Particulars | Narration | Debit Amount",
    },
    "erp-cash-voucher": {
        "title": "CASH VOUCHER",
        "party_label": "Payee / Receiver",
        "ref_label": "Cash Account: {{document.account}} | Mode: Cash",
        "columns": "Particulars | Narration | Cash Amount",
    },
    "erp-bank-voucher": {
        "title": "BANK VOUCHER",
        "party_label": "Payee / Receiver",
        "ref_label": "Bank Account: {{document.account}} | UTR/Cheque: {{document.reference}}",
        "columns": "Particulars | Bank Ref | Amount",
    },
}


def build_payment_receipts_config(category: str, variant: str) -> dict:
    """Return a complete, visually distinct A4 scene config for Classic or Modern."""
    spec = PAYMENT_RECEIPTS_CATEGORIES[category]
    is_modern = variant.lower() == "modern"
    accent = "#2563eb" if is_modern else "#1e293b"
    header_bg = "#eff6ff" if is_modern else "#f8fafc"
    elements = [
        {"element_type": "shape", "x": 0, "y": 0, "width": 794, "height": 120, "z_index": 1, "content": "", "style": {"background_color": header_bg, "border_radius": 0}},
        {"element_type": "image", "x": 36, "y": 24, "width": 72, "height": 72, "z_index": 2, "content": "{{company.logo_url}}", "style": {"fit": "contain"}},
        {"element_type": "text", "x": 124, "y": 26, "width": 320, "height": 28, "z_index": 3, "content": "{{company.name}}", "style": {"font_size": 20, "font_weight": "700", "color": accent}},
        {"element_type": "text", "x": 124, "y": 56, "width": 320, "height": 40, "z_index": 3, "content": "{{company.address}} | GSTIN: {{company.gstin}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 460, "y": 26, "width": 298, "height": 32, "z_index": 3, "content": spec["title"], "style": {"font_size": 22, "font_weight": "700", "color": accent, "text_align": "right"}},
        {"element_type": "text", "x": 460, "y": 62, "width": 298, "height": 40, "z_index": 3, "content": "Voucher No: {{document.number}} | Date: {{document.date}}", "style": {"font_size": 12, "color": "#334155", "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 140, "width": 350, "height": 70, "z_index": 4, "content": f"{spec['party_label']}:\n{{{{party.name}}}}\n{{{{party.address}}}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 410, "y": 140, "width": 348, "height": 70, "z_index": 4, "content": f"{spec['ref_label']}\nStatus: {{{{document.status}}}}", "style": {"font_size": 12, "color": "#334155", "text_align": "right" if is_modern else "left"}},
        {"element_type": "shape", "x": 36, "y": 230, "width": 722, "height": 34, "z_index": 5, "content": "", "style": {"background_color": accent, "border_radius": 4 if is_modern else 0}},
        {"element_type": "text", "x": 46, "y": 238, "width": 702, "height": 20, "z_index": 6, "content": spec["columns"], "style": {"font_size": 12, "font_weight": "700", "color": "#ffffff"}},
        {"element_type": "text", "x": 36, "y": 272, "width": 722, "height": 260, "z_index": 6, "content": "{{items_table}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 460, "y": 560, "width": 298, "height": 50, "z_index": 7, "content": "Total Amount: {{totals.grand_total}}", "style": {"font_size": 15, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 560, "width": 400, "height": 60, "z_index": 7, "content": "Amount in Words:\n{{totals.amount_in_words}}", "style": {"font_size": 11, "color": "#334155"}},
        {"element_type": "text", "x": 36, "y": 660, "width": 440, "height": 70, "z_index": 8, "content": "Narration:\n{{document.narration}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 520, "y": 680, "width": 238, "height": 60, "z_index": 8, "content": "For {{company.name}}\n\nAuthorized Signatory", "style": {"font_size": 11, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
    ]
    return {
        "schema": "jaistech.studio.scene.v1",
        "project": {"width": 794, "height": 1123, "background_color": "#FFFFFF", "metadata": {"paper_size": "A4", "variant": variant}},
        "pages": [],
        "elements": elements,
    }
