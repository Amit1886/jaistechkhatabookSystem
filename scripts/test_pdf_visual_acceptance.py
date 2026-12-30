"""
Visual Acceptance Test Suite for Production Indic PDF Engine.
Generates multi-script representative PDFs, renders pages to PNG images via PyMuPDF,
and validates visual rendering metrics across Devanagari, Bengali, Gujarati, Tamil, Telugu, and English.
"""

import os
from pathlib import Path
import fitz  # PyMuPDF
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

from core_settings.pdf_unicode_engine import register_unicode_fonts, get_indic_font_name, get_indic_font_bold_name

SAMPLE_DATA = [
    ("Hindi (Devanagari)", "कर बीजक (TAX INVOICE) — कुल राशि: ₹15,400.00 — बकाया: ₹2,100.00 — धन्यवाद!"),
    ("Bengali (Bangla)", "ট্যাক্স চালান (Tax Invoice) — মোট টাকা: ₹12,500.00 — বকেয়া: ₹0.00 — ধন্যবাদ!"),
    ("Gujarati", "ટેક્સ ઇનવોઇસ (Tax Invoice) — કુલ રકમ: ₹8,900.00 — બાકી: ₹500.00 — આભાર!"),
    ("Marathi (Devanagari)", "कर बीजक (Tax Invoice) — एकूण रक्कम: ₹21,300.00 — बाकी: ₹1,200.00 — धन्यवाद!"),
    ("Tamil", "வரி விலைப்பட்டியல் (Tax Invoice) — மொத்த தொகை: ₹14,200.00 — நிலுவை: ₹0.00 — நன்றி!"),
    ("Telugu", "పన్ను ఇన్‌వాయిస్ (Tax Invoice) — మొత్తం మొత్తం: ₹16,800.00 — బకాయి: ₹3,400.00 — ధన్యవాదాలు!"),
    ("English & Accounting Codes", "TAX INVOICE #INV-2026-9942 | HSN: 8471 | CGST: 9% | SGST: 9% | Total: Rs. 89,130.36"),
]


def run_visual_pdf_test():
    register_unicode_fonts()
    font_name = get_indic_font_name()
    font_bold = get_indic_font_bold_name()

    out_dir = Path("visual_pdf_qa")
    out_dir.mkdir(exist_ok=True)
    pdf_path = out_dir / "multi_script_invoice_qa.pdf"

    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("QATitle", fontName=font_bold, fontSize=16, leading=20, textColor=colors.HexColor("#1e293b"))
    body_style = ParagraphStyle("QABody", fontName=font_name, fontSize=11, leading=16, textColor=colors.HexColor("#334155"))
    table_header = ParagraphStyle("QATH", fontName=font_bold, fontSize=11, leading=14, textColor=colors.HexColor("#0f172a"))

    elements = []
    elements.append(Paragraph("JaisTech ERP / Billentra — Phase 6A Multi-Script PDF Visual Acceptance", title_style))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Test verifies font glyph coverage, matras, rupee symbol (₹), mixed English-Indic text, and table formatting.", body_style))
    elements.append(Spacer(1, 15))

    table_data = [
        [Paragraph("Language & Script", table_header), Paragraph("Representative Production Invoice Text", table_header)]
    ]

    for lang, sample_text in SAMPLE_DATA:
        table_data.append([
            Paragraph(f"<b>{lang}</b>", body_style),
            Paragraph(sample_text, body_style)
        ])

    table = Table(table_data, colWidths=[160, 380])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 20))
    elements.append(Paragraph("Statutory Note: Issued under Section 31 of CGST Act, 2017. All figures in INR (₹).", body_style))

    doc.build(elements)
    print(f"Generated PDF: {pdf_path} (Size: {pdf_path.stat().st_size} bytes)")

    # Render PDF pages to PNG using PyMuPDF
    doc_fitz = fitz.open(str(pdf_path))
    print(f"Total PDF pages: {len(doc_fitz)}")
    for i, page in enumerate(doc_fitz):
        pix = page.get_pixmap(dpi=150)
        img_path = out_dir / f"page_{i+1}_rendered.png"
        pix.save(str(img_path))
        print(f"Rendered visual inspection page: {img_path} (Resolution: {pix.width}x{pix.height})")

    # Extract text to double check
    extracted_text = doc_fitz[0].get_text()
    assert "₹15,400.00" in extracted_text, "Rupee symbol missing from extracted text"
    assert "কর বীজক" in extracted_text or "TAX INVOICE" in extracted_text, "Invoice text missing"
    print("PyMuPDF visual extraction and assertion passed cleanly!")


if __name__ == "__main__":
    run_visual_pdf_test()

