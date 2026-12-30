"""Factory for the 18 Sales & Billing master DesignTemplate configurations."""

SALES_BILLING_CATEGORIES = {
    "erp-invoice": {
        "title": "INVOICE",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": True,
        "columns": "Item | Qty | Rate | Tax | Amount",
    },
    "erp-tax-invoice": {
        "title": "TAX INVOICE",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": True,
        "columns": "Item | HSN | Qty | Rate | GST | Amount",
    },
    "erp-quotation": {
        "title": "QUOTATION",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": False,
        "columns": "Item | Qty | Rate | Discount | Amount",
    },
    "erp-estimate": {
        "title": "ESTIMATE",
        "number_token": "{{document.number}}",
        "show_tax": False,
        "show_paid_due": False,
        "columns": "Item | Qty | Rate | Amount",
    },
    "erp-sales-order": {
        "title": "SALES ORDER",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": False,
        "columns": "Item | Qty | Rate | Tax | Amount",
    },
    "erp-sales-voucher": {
        "title": "SALES VOUCHER",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": True,
        "columns": "Particulars | Qty | Rate | Amount",
    },
    "erp-delivery-challan": {
        "title": "DELIVERY CHALLAN",
        "number_token": "{{document.number}}",
        "show_tax": False,
        "show_paid_due": False,
        "columns": "Item | Description | Qty | Unit",
    },
    "erp-credit-note": {
        "title": "CREDIT NOTE",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": False,
        "columns": "Item | Reason | Qty | Rate | Amount",
    },
    "erp-debit-note": {
        "title": "DEBIT NOTE",
        "number_token": "{{document.number}}",
        "show_tax": True,
        "show_paid_due": False,
        "columns": "Item | Reason | Qty | Rate | Amount",
    },
}


from content_studio.canva_design_families import pick_family


def build_sales_billing_config(category: str, variant: str, template_id: int | None = None) -> dict:
    """Return a complete, visually & structurally distinct A4 scene config."""
    spec = SALES_BILLING_CATEGORIES[category]
    is_modern = variant.lower() == "modern"
    fam = pick_family(template_id) if template_id else {"name": variant, "layout": "top_band" if is_modern else "left_clean", "accent": "#2563eb" if is_modern else "#1e293b", "panel": "#eff6ff" if is_modern else "#f8fafc"}
    lay = fam["layout"]
    accent = fam["accent"]
    header_bg = fam["panel"]
    is_side = lay in ("side_stripe", "dark_sidebar")
    is_dark_hdr = lay in ("dark_header", "color_block")
    is_center = lay == "centered_serif"

    x0 = 48 if is_side else 36
    w_full = 794 - x0 - 36
    hdr_h = 136 if is_dark_hdr else (104 if is_center else 120)
    hdr_fg = "#ffffff" if is_dark_hdr else accent
    hdr_sub = "#e2e8f0" if is_dark_hdr else "#475569"
    tbl_y = hdr_h + 110
    tot_x = x0 if lay in ("split_header", "card_totals") else 460

    elements = []
    if is_side:
        elements.append({"element_type": "shape", "x": 0, "y": 0, "width": 28, "height": 1123, "z_index": 1, "content": "", "style": {"background_color": accent, "border_radius": 0}})
    elif is_center:
        elements.append({"element_type": "shape", "x": 0, "y": 0, "width": 794, "height": 10, "z_index": 1, "content": "", "style": {"background_color": accent, "border_radius": 0}})
    else:
        elements.append({"element_type": "shape", "x": 0, "y": 0, "width": 794, "height": hdr_h, "z_index": 1, "content": "", "style": {"background_color": accent if is_dark_hdr else header_bg, "border_radius": 0}})

    if is_center:
        elements.extend([
            {"element_type": "image", "x": 365, "y": 18, "width": 64, "height": 48, "z_index": 2, "content": "{{company.logo_url}}", "style": {"fit": "contain"}},
            {"element_type": "text", "x": 197, "y": 68, "width": 400, "height": 26, "z_index": 3, "content": "{{company.name}} — " + spec["title"], "style": {"font_size": 20, "font_weight": "700", "color": accent, "text_align": "center"}},
            {"element_type": "text", "x": 197, "y": 96, "width": 400, "height": 24, "z_index": 3, "content": f"No: {spec['number_token']} | Date: {{{{document.date}}}}", "style": {"font_size": 11, "color": "#475569", "text_align": "center"}},
        ])
    else:
        elements.extend([
            {"element_type": "image", "x": x0, "y": 22, "width": 70, "height": 70, "z_index": 2, "content": "{{company.logo_url}}", "style": {"fit": "contain"}},
            {"element_type": "text", "x": x0 + 86, "y": 24, "width": 310, "height": 28, "z_index": 3, "content": "{{company.name}}", "style": {"font_size": 20, "font_weight": "700", "color": hdr_fg}},
            {"element_type": "text", "x": x0 + 86, "y": 54, "width": 310, "height": 40, "z_index": 3, "content": "{{company.address}} | GSTIN: {{company.gstin}}", "style": {"font_size": 11, "color": hdr_sub}},
            {"element_type": "text", "x": 470, "y": 24, "width": 288, "height": 32, "z_index": 3, "content": spec["title"], "style": {"font_size": 24, "font_weight": "700", "color": hdr_fg, "text_align": "right"}},
            {"element_type": "text", "x": 470, "y": 60, "width": 288, "height": 40, "z_index": 3, "content": f"No: {spec['number_token']} | Date: {{{{document.date}}}}", "style": {"font_size": 12, "color": hdr_sub, "text_align": "right"}},
        ])

    elements.extend([
        {"element_type": "text", "x": x0, "y": hdr_h + 20, "width": 340, "height": 70, "z_index": 4, "content": "Bill To:\n{{party.name}}\n{{party.address}}\nGSTIN: {{party.gstin}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 416, "y": hdr_h + 20, "width": 342, "height": 70, "z_index": 4, "content": "Ship To / Reference:\n{{document.shipping_address}}\nStatus: {{document.status}}", "style": {"font_size": 12, "color": "#334155", "text_align": "right" if is_modern else "left"}},
        {"element_type": "shape", "x": x0, "y": tbl_y, "width": w_full, "height": 34, "z_index": 5, "content": "", "style": {"background_color": accent, "border_radius": 4 if is_modern else 0}},
        {"element_type": "text", "x": x0 + 10, "y": tbl_y + 8, "width": w_full - 20, "height": 20, "z_index": 6, "content": spec["columns"], "style": {"font_size": 12, "font_weight": "700", "color": "#ffffff"}},
        {"element_type": "text", "x": x0, "y": tbl_y + 42, "width": w_full, "height": 310, "z_index": 6, "content": "{{items_table}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": tot_x, "y": tbl_y + 370, "width": 298, "height": 90, "z_index": 7, "content": "Subtotal: {{totals.subtotal}}\nDiscount: {{totals.discount}}" + ("\nTax: {{totals.tax}}" if spec["show_tax"] else "") + "\nGrand Total: {{totals.grand_total}}", "style": {"font_size": 13, "font_weight": "700", "color": "#0f172a", "text_align": "right" if tot_x == 460 else "left"}},
        {"element_type": "text", "x": x0 if tot_x == 460 else 416, "y": tbl_y + 370, "width": 340, "height": 60, "z_index": 7, "content": "Amount in Words:\n{{totals.amount_in_words}}", "style": {"font_size": 11, "color": "#334155"}},
        {"element_type": "text", "x": x0, "y": tbl_y + 490, "width": 420, "height": 70, "z_index": 8, "content": "Notes & Terms:\n{{document.terms}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 520, "y": tbl_y + 500, "width": 238, "height": 60, "z_index": 8, "content": "For {{company.name}}\n\nAuthorized Signatory", "style": {"font_size": 11, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
    ])
    if spec["show_paid_due"]:
        elements.append({"element_type": "text", "x": tot_x, "y": tbl_y + 462, "width": 298, "height": 26, "z_index": 7, "content": "Paid: {{totals.paid}} | Due: {{totals.due}}", "style": {"font_size": 11, "color": "#334155", "text_align": "right" if tot_x == 460 else "left"}})
    return {
        "schema": "jaistech.studio.scene.v1",
        "project": {"width": 794, "height": 1123, "background_color": "#FFFFFF", "metadata": {"paper_size": "A4", "variant": variant, "design_family": fam["name"]}},
        "pages": [],
        "elements": elements,
    }
