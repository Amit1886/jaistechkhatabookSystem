"""10 original, A4 print-ready Estimate / Quotation HTML/CSS designs for Billentra."""

ESTIMATE_DESIGNS = [
    {
        "slug": "billentra-est-corporate-professional",
        "name": "Corporate Professional Estimate",
        "family": "Corporate Professional",
        "color": "#1E3A8A",
        "description": "Strong company header, structured customer panel, and executive totals block.",
        "layout_class": "est-corporate-pro",
        "header_style": "display:flex;justify-content:space-between;align-items:flex-start;border-bottom:3px solid #1E3A8A;padding-bottom:14px;margin-bottom:16px;",
        "table_style": "width:100%;border-collapse:collapse;margin:14px 0;",
        "th_style": "background:#1E3A8A;color:#fff;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>HSN/SAC</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Tax</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-modern-gst",
        "name": "Modern GST Estimate",
        "family": "Modern GST",
        "color": "#4953CF",
        "description": "GSTIN, HSN/SAC, CGST/SGST/IGST tax breakdown presentation.",
        "layout_class": "est-modern-gst",
        "header_style": "background:#4953CF;color:#fff;padding:16px;border-radius:8px;display:flex;justify-content:space-between;margin-bottom:16px;",
        "table_style": "width:100%;border-collapse:collapse;border:1px solid #cbd5e1;margin:14px 0;",
        "th_style": "background:#EEF2FF;color:#312E81;padding:8px;border-bottom:2px solid #4953CF;font-size:12px;",
        "extra_cols": "<th>HSN/SAC</th><th>Qty</th><th>Rate</th><th>CGST/SGST</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-classic-business",
        "name": "Classic Business Estimate",
        "family": "Classic Business",
        "color": "#1E293B",
        "description": "Traditional business document with formal typography and clear borders.",
        "layout_class": "est-classic-biz",
        "header_style": "text-align:center;border:2px solid #1E293B;padding:12px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;border:1px solid #1E293B;margin:12px 0;",
        "th_style": "background:#F1F5F9;color:#0F172A;border:1px solid #1E293B;padding:7px;font-size:12px;",
        "extra_cols": "<th>HSN</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-minimal-elegant",
        "name": "Minimal Elegant Estimate",
        "family": "Minimal Elegant",
        "color": "#334155",
        "description": "Whitespace-first clean typography with subtle separators and compact totals.",
        "layout_class": "est-minimal-elegant",
        "header_style": "display:flex;justify-content:space-between;border-bottom:1px solid #e2e8f0;padding-bottom:16px;margin-bottom:20px;",
        "table_style": "width:100%;border-collapse:collapse;margin:16px 0;",
        "th_style": "border-bottom:1px solid #94a3b8;color:#475569;padding:8px 4px;text-align:left;font-size:11px;text-transform:uppercase;",
        "extra_cols": "<th>Qty</th><th>Rate</th><th>Discount</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-retail-estimate",
        "name": "Retail Estimate",
        "family": "Retail Estimate",
        "color": "#059669",
        "description": "Product-focused item table with quantity, unit, rate, discount, and GST.",
        "layout_class": "est-retail",
        "header_style": "display:flex;justify-content:space-between;border-left:6px solid #059669;padding-left:12px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;margin:12px 0;",
        "th_style": "background:#ECFDF5;color:#065F46;padding:8px;border-bottom:2px solid #059669;font-size:12px;",
        "extra_cols": "<th>Qty</th><th>Unit</th><th>MRP/Rate</th><th>Disc</th><th>GST</th><th>Net</th>",
    },
    {
        "slug": "billentra-est-wholesale-estimate",
        "name": "Wholesale Estimate",
        "family": "Wholesale Estimate",
        "color": "#0F766E",
        "description": "Dense item table for bulk quantities, pricing tiers, and tax columns.",
        "layout_class": "est-wholesale",
        "header_style": "display:flex;justify-content:space-between;background:#F0FDFA;border:1px solid #99F6E4;padding:12px;margin-bottom:12px;",
        "table_style": "width:100%;border-collapse:collapse;font-size:11px;margin:10px 0;",
        "th_style": "background:#0F766E;color:#fff;padding:6px;text-align:left;",
        "extra_cols": "<th>HSN</th><th>Bulk Qty</th><th>Unit</th><th>Rate</th><th>Tax%</th><th>Total</th>",
    },
    {
        "slug": "billentra-est-construction-boq",
        "name": "Construction BOQ Estimate",
        "family": "Construction BOQ",
        "color": "#B45309",
        "description": "Work description, measurements, units, material/labour costs, and project summary.",
        "layout_class": "est-construction-boq",
        "header_style": "display:flex;justify-content:space-between;border-top:5px solid #B45309;padding-top:12px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;border:1px solid #d6d3d1;margin:12px 0;",
        "th_style": "background:#FEF3C7;color:#78350F;padding:7px;border:1px solid #d6d3d1;font-size:12px;",
        "extra_cols": "<th>Measurements</th><th>Unit</th><th>Material</th><th>Labour</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-service-estimate",
        "name": "Service Estimate",
        "family": "Service Estimate",
        "color": "#7C3AED",
        "description": "Service description, hours/quantity, professional fees, taxes, and scope of work.",
        "layout_class": "est-service",
        "header_style": "display:flex;justify-content:space-between;border-bottom:2px dashed #7C3AED;padding-bottom:12px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;margin:14px 0;",
        "th_style": "background:#F5F3FF;color:#5B21B6;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>SAC</th><th>Hours/Qty</th><th>Fee Rate</th><th>Tax</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-premium-executive",
        "name": "Premium Executive Estimate",
        "family": "Premium Executive",
        "color": "#0F172A",
        "description": "Distinctive branded header, accent panels, strong typography, and signature area.",
        "layout_class": "est-premium-exec",
        "header_style": "background:#0F172A;color:#F8FAFC;padding:18px;display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;",
        "table_style": "width:100%;border-collapse:collapse;margin:14px 0;",
        "th_style": "background:#1E293B;color:#F8FAFC;padding:9px;text-align:left;font-size:12px;",
        "extra_cols": "<th>HSN/SAC</th><th>Qty</th><th>Rate</th><th>Tax</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-compact-business",
        "name": "Compact Business Estimate",
        "family": "Compact Business",
        "color": "#475569",
        "description": "Space-efficient layout for short estimates and small businesses.",
        "layout_class": "est-compact",
        "header_style": "display:flex;justify-content:space-between;border-bottom:2px solid #475569;padding-bottom:8px;margin-bottom:10px;",
        "table_style": "width:100%;border-collapse:collapse;font-size:11px;margin:8px 0;",
        "th_style": "background:#E2E8F0;color:#1E293B;padding:5px;text-align:left;",
        "extra_cols": "<th>Qty</th><th>Rate</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-product-catalogue",
        "name": "Product Catalogue Estimate",
        "family": "Product Catalogue",
        "color": "#0284C7",
        "description": "SKU & product specification columns with unit pricing.",
        "layout_class": "est-product-catalogue",
        "header_style": "display:flex;justify-content:space-between;border-bottom:3px solid #0284C7;padding-bottom:10px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;margin:12px 0;",
        "th_style": "background:#E0F2FE;color:#0369A1;padding:7px;text-align:left;font-size:12px;",
        "extra_cols": "<th>SKU</th><th>Specs</th><th>Qty</th><th>Rate</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-detailed-project-cost",
        "name": "Detailed Project Cost Estimate",
        "family": "Detailed Project Cost",
        "color": "#4338CA",
        "description": "Milestone-oriented project cost breakdown with phase totals.",
        "layout_class": "est-project-cost",
        "header_style": "background:#EEF2FF;border-left:5px solid #4338CA;padding:14px;display:flex;justify-content:space-between;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;margin:12px 0;",
        "th_style": "background:#4338CA;color:#fff;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>Phase</th><th>Est. Hours</th><th>Rate</th><th>Tax</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-contractor-labour-material",
        "name": "Contractor Labour & Material Estimate",
        "family": "Contractor Labour & Material",
        "color": "#9A3412",
        "description": "Split material and labour cost columns for contractors.",
        "layout_class": "est-contractor-lm",
        "header_style": "display:flex;justify-content:space-between;border:2px solid #9A3412;padding:12px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;border:1px solid #fed7aa;margin:12px 0;",
        "th_style": "background:#FFEDD5;color:#9A3412;padding:7px;font-size:12px;",
        "extra_cols": "<th>Material</th><th>Labour</th><th>Qty</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-elegant-color-header",
        "name": "Elegant Color Header Estimate",
        "family": "Elegant Color Header",
        "color": "#BE185D",
        "description": "Full-width accent header with refined spacing and clean totals.",
        "layout_class": "est-elegant-color",
        "header_style": "background:#BE185D;color:#fff;padding:16px;border-radius:10px;display:flex;justify-content:space-between;margin-bottom:16px;",
        "table_style": "width:100%;border-collapse:collapse;margin:12px 0;",
        "th_style": "border-bottom:2px solid #BE185D;color:#9D174D;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-professional-bw",
        "name": "Professional Black & White Estimate",
        "family": "Professional Black & White",
        "color": "#111827",
        "description": "High-contrast monochrome laser-print friendly estimate.",
        "layout_class": "est-prof-bw",
        "header_style": "display:flex;justify-content:space-between;border-bottom:3px solid #111827;padding-bottom:10px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;border:1px solid #111827;margin:12px 0;",
        "th_style": "background:#111827;color:#fff;padding:7px;text-align:left;font-size:12px;",
        "extra_cols": "<th>HSN</th><th>Qty</th><th>Rate</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-modern-sidebar",
        "name": "Modern Sidebar Estimate",
        "family": "Modern Sidebar",
        "color": "#0D9488",
        "description": "Left-accented metadata bar with wide item breakdown.",
        "layout_class": "est-modern-sidebar",
        "header_style": "border-left:8px solid #0D9488;padding-left:14px;display:flex;justify-content:space-between;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;margin:12px 0;",
        "th_style": "background:#CCFBF1;color:#115E59;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>Qty</th><th>Rate</th><th>Tax</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-traditional-indian",
        "name": "Traditional Indian Business Estimate",
        "family": "Traditional Indian Business",
        "color": "#78350F",
        "description": "Classic Indian vyapar estimate with HSN, GST, and terms.",
        "layout_class": "est-trad-indian",
        "header_style": "text-align:center;border-top:4px double #78350F;border-bottom:4px double #78350F;padding:10px;margin-bottom:12px;",
        "table_style": "width:100%;border-collapse:collapse;border:1px solid #78350F;margin:10px 0;",
        "th_style": "background:#FEF3C7;color:#78350F;border:1px solid #78350F;padding:6px;font-size:12px;",
        "extra_cols": "<th>HSN</th><th>Qty</th><th>Unit</th><th>Rate</th><th>GST</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-detailed-tax-breakdown",
        "name": "Detailed Tax Breakdown Estimate",
        "family": "Detailed Tax Breakdown",
        "color": "#1D4ED8",
        "description": "Explicit CGST, SGST, IGST, and taxable value columns.",
        "layout_class": "est-detailed-tax",
        "header_style": "display:flex;justify-content:space-between;border-bottom:2px solid #1D4ED8;padding-bottom:12px;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;font-size:11px;margin:12px 0;",
        "th_style": "background:#DBEAFE;color:#1E40AF;padding:6px;text-align:left;",
        "extra_cols": "<th>HSN</th><th>Taxable</th><th>CGST</th><th>SGST</th><th>IGST</th><th>Total</th>",
    },
    {
        "slug": "billentra-est-image-product-showcase",
        "name": "Image & Product Showcase Estimate",
        "family": "Image Product Showcase",
        "color": "#6D28D9",
        "description": "Visual product-ready estimate with item highlight rows.",
        "layout_class": "est-product-showcase",
        "header_style": "background:#F5F3FF;border-bottom:3px solid #6D28D9;padding:14px;display:flex;justify-content:space-between;margin-bottom:14px;",
        "table_style": "width:100%;border-collapse:collapse;margin:12px 0;",
        "th_style": "background:#6D28D9;color:#fff;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>Item Code</th><th>Qty</th><th>Rate</th><th>Amount</th>",
    },
    {
        "slug": "billentra-est-multipage-proposal",
        "name": "Multi-page Project Proposal Estimate",
        "family": "Multi-page Project Proposal",
        "color": "#334155",
        "description": "Structured proposal layout with repeating table headers for multi-page print.",
        "layout_class": "est-multipage-proposal",
        "header_style": "display:flex;justify-content:space-between;border-top:4px solid #334155;border-bottom:1px solid #cbd5e1;padding:12px 0;margin-bottom:16px;",
        "table_style": "width:100%;border-collapse:collapse;margin:14px 0;",
        "th_style": "background:#334155;color:#fff;padding:8px;text-align:left;font-size:12px;",
        "extra_cols": "<th>Deliverable</th><th>Timeline</th><th>Qty</th><th>Rate</th><th>Amount</th>",
    },
]


def build_estimate_html(spec: dict) -> str:
    """Build a complete, A4 print-ready HTML5 Estimate/Quotation template."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  @page {{ size: A4; margin: 12mm; }}
  body {{ font-family: Inter, system-ui, sans-serif; color: #0f172a; margin: 0; padding: 16px; }}
  .{spec['layout_class']} {{ max-width: 794px; margin: 0 auto; }}
  .est-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; font-size: 12px; }}
  .est-box {{ border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; background: #f8fafc; }}
  .est-totals {{ width: 280px; margin-left: auto; font-size: 12px; border-top: 2px solid {spec['color']}; padding-top: 8px; }}
  .est-footer {{ margin-top: 18px; padding-top: 10px; border-top: 1px solid #e2e8f0; display: flex; justify-content: space-between; font-size: 11px; color: #475569; }}
  @media print {{ body {{ padding: 0; }} thead {{ display: table-header-group; }} }}
</style>
</head>
<body>
<div class="{spec['layout_class']}">
  <div style="{spec['header_style']}">
    <div>
      <div style="font-size:18px;font-weight:700;">{{{{ company.name|default:'Billentra Enterprise' }}}}</div>
      <div style="font-size:11px;opacity:.85;">GSTIN: {{{{ company.gstin|default:'27AABCU9603R1ZM' }}}}</div>
    </div>
    <div style="text-align:right;">
      <div style="font-size:16px;font-weight:700;">{{{{ document_title|default:'Estimate / Quotation' }}}}</div>
      <div style="font-size:11px;">No: {{{{ document_number|default:'EST-2026-001' }}}} | Date: {{{{ document_date|default:'-' }}}}</div>
    </div>
  </div>
  <div class="est-grid">
    <div class="est-box"><strong>Estimate For:</strong><br>{{{{ party.name|default:'Sample Customer' }}}}<br>GSTIN: {{{{ party.gstin|default:'-' }}}}</div>
    <div class="est-box"><strong>Estimate Details:</strong><br>Valid Until: {{{{ valid_until|default:'-' }}}}<br>Ref: {{{{ reference_number|default:'-' }}}}</div>
  </div>
  <table style="{spec['table_style']}">
    <thead><tr><th style="{spec['th_style']}">Description</th>{spec['extra_cols']}</tr></thead>
    <tbody><tr><td style="padding:8px;border-bottom:1px solid #e2e8f0;">Sample Item / Scope</td><td colspan="5" style="padding:8px;border-bottom:1px solid #e2e8f0;text-align:right;">{{% if total_amount is not None and total_amount != "" %}}{{{{ total_amount }}}}{{% else %}}0.00{{% endif %}}</td></tr></tbody>
  </table>
  <div class="est-totals">
    <div style="display:flex;justify-content:space-between;font-weight:700;font-size:14px;">
      <span>Estimated Total:</span>
      <span>{{% if total_amount is not None and total_amount != "" %}}{{{{ total_amount }}}}{{% else %}}0.00{{% endif %}}</span>
    </div>
  </div>
  <div class="est-footer">
    <div><strong>Terms &amp; Conditions:</strong> {{{{ terms|default:'Subject to standard terms.' }}}}</div>
    <div style="text-align:right;"><strong>Authorized Signatory</strong></div>
  </div>
</div>
</body>
</html>"""
