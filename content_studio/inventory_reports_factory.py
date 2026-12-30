"""Factory for the 12 Inventory master DesignTemplate configurations (IDs 77-88)."""

INVENTORY_REPORT_CATEGORIES = {
    "erp-stock-register": {
        "title": "STOCK REGISTER",
        "columns_compact": "Product | Unit | Current Qty | Value",
        "columns_detailed": "SKU | Product | Category | Unit | Opening | Inward | Outward | Closing",
    },
    "erp-stock-ledger": {
        "title": "STOCK LEDGER",
        "columns_compact": "Date | Product | Inward | Outward | Balance",
        "columns_detailed": "Date | Ref | Product | Type | Inward | Outward | Running Balance",
    },
    "erp-stock-movement": {
        "title": "STOCK MOVEMENT",
        "columns_compact": "Date | Product | Type | Qty",
        "columns_detailed": "Date | Ref | Source | Destination | Product | Qty | Type",
    },
    "erp-stock-valuation": {
        "title": "STOCK VALUATION",
        "columns_compact": "Product | Qty | Cost | Valuation",
        "columns_detailed": "SKU | Product | Qty | Unit Cost | Valuation | Share %",
    },
    "erp-low-stock-report": {
        "title": "LOW STOCK REPORT",
        "columns_compact": "Product | Current | Reorder Level | Shortage",
        "columns_detailed": "SKU | Product | Current Stock | Min Level | Reorder Level | Shortage",
    },
    "erp-product-sales-report": {
        "title": "PRODUCT-WISE SALES",
        "columns_compact": "Product | Sold Qty | Sales Value",
        "columns_detailed": "SKU | Product | Sold Qty | Gross | Discount | Tax | Net Sales",
    },
}


def build_inventory_reports_config(category: str, variant: str) -> dict:
    """Return a complete, visually distinct A4 scene config for Compact or Detailed."""
    spec = INVENTORY_REPORT_CATEGORIES[category]
    is_detailed = variant.lower() == "detailed"
    accent = "#1d4ed8" if is_detailed else "#1e293b"
    header_bg = "#eff6ff" if is_detailed else "#f8fafc"
    cols = spec["columns_detailed"] if is_detailed else spec["columns_compact"]
    elements = [
        {"element_type": "shape", "x": 0, "y": 0, "width": 794, "height": 110, "z_index": 1, "content": "", "style": {"background_color": header_bg, "border_radius": 0}},
        {"element_type": "image", "x": 36, "y": 20, "width": 64, "height": 64, "z_index": 2, "content": "{{company.logo_url}}", "style": {"fit": "contain"}},
        {"element_type": "text", "x": 116, "y": 22, "width": 340, "height": 28, "z_index": 3, "content": "{{company.name}}", "style": {"font_size": 19, "font_weight": "700", "color": accent}},
        {"element_type": "text", "x": 116, "y": 52, "width": 340, "height": 36, "z_index": 3, "content": "{{company.address}} | GSTIN: {{company.gstin}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 460, "y": 22, "width": 298, "height": 30, "z_index": 3, "content": spec["title"], "style": {"font_size": 21, "font_weight": "700", "color": accent, "text_align": "right"}},
        {"element_type": "text", "x": 460, "y": 56, "width": 298, "height": 36, "z_index": 3, "content": "Period: {{report.period}} | Generated: {{report.generated_at}}", "style": {"font_size": 11, "color": "#334155", "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 126, "width": 400, "height": 36, "z_index": 4, "content": "Warehouse / Scope: {{report.scope}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 450, "y": 126, "width": 308, "height": 36, "z_index": 4, "content": "Total Items: {{totals.item_count}}", "style": {"font_size": 12, "font_weight": "700", "color": "#334155", "text_align": "right"}},
        {"element_type": "shape", "x": 36, "y": 176, "width": 722, "height": 32, "z_index": 5, "content": "", "style": {"background_color": accent, "border_radius": 4 if is_detailed else 0}},
        {"element_type": "text", "x": 46, "y": 183, "width": 702, "height": 20, "z_index": 6, "content": cols, "style": {"font_size": 11 if is_detailed else 12, "font_weight": "700", "color": "#ffffff"}},
        {"element_type": "text", "x": 36, "y": 216, "width": 722, "height": 540, "z_index": 6, "content": "{{items_table}}", "style": {"font_size": 11 if is_detailed else 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 36, "y": 780, "width": 350, "height": 50, "z_index": 7, "content": "Total Quantity: {{totals.total_qty}}", "style": {"font_size": 12, "font_weight": "700", "color": "#0f172a"}},
        {"element_type": "text", "x": 450, "y": 780, "width": 308, "height": 50, "z_index": 7, "content": "Total Value: {{totals.total_value}}", "style": {"font_size": 13, "font_weight": "700", "color": accent, "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 860, "width": 440, "height": 50, "z_index": 8, "content": "Notes: {{report.notes}}", "style": {"font_size": 10, "color": "#475569"}},
        {"element_type": "text", "x": 520, "y": 860, "width": 238, "height": 50, "z_index": 8, "content": "Authorized Signatory | Page {{page.number}}", "style": {"font_size": 10, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
    ]
    return {
        "schema": "jaistech.studio.scene.v1",
        "project": {"width": 794, "height": 1123, "background_color": "#FFFFFF", "metadata": {"paper_size": "A4", "variant": variant}},
        "pages": [],
        "elements": elements,
    }
