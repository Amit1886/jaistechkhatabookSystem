import os
import sys
import re
import json
from io import BytesIO
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
EV_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18B3F4_Evidence_20261229_195758")
sys.path.insert(0, ROOT)
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client
from django.db.models import Sum
from xhtml2pdf import pisa
from playwright.sync_api import sync_playwright

from content_studio.models import DesignProject, DesignElement
from printer_config.models import PrintTemplate
from printer_config.canvas_adapter import CanvasToPrintAdapter
from printer_config.services.context_builder import build_document_context
from orders.models import Order

User = get_user_model()


def get_financial_snapshot():
    return {
        "order_count": Order.objects.count(),
        "order_total": str(Order.objects.aggregate(s=Sum("total_amount"))["s"] or 0),
    }


def render_project_html_pdf(project_id, out_prefix):
    project = DesignProject.objects.get(id=project_id)
    pt = PrintTemplate.objects.filter(design_project=project).first()
    if not pt:
        pt = PrintTemplate.objects.first()
        pt.design_project = project
    adapter = CanvasToPrintAdapter(pt)
    ctx = build_document_context("invoice", source_model="order", source_id=1)
    html_str, css_str = adapter.render_html(ctx)
    html_path = EV_DIR / f"{out_prefix}.html"
    html_path.write_text(html_str, encoding="utf-8")

    pdf_buf = BytesIO()
    pisa_status = pisa.CreatePDF(html_str, dest=pdf_buf)
    pdf_bytes = pdf_buf.getvalue()
    pdf_path = EV_DIR / f"{out_prefix}.pdf"
    pdf_path.write_bytes(pdf_bytes)
    return html_str, pdf_bytes, pisa_status.err


def main():
    baseline_fin = get_financial_snapshot()
    (EV_DIR / "financial_baseline.json").write_text(json.dumps(baseline_fin, indent=2), encoding="utf-8")

    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

    console_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies([{
            "name": "sessionid",
            "value": session_id,
            "domain": "127.0.0.1",
            "path": "/",
        }])
        page = context.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        editor_url = "http://127.0.0.1:8792/studio/designs/113/editor/"
        page.goto(editor_url, wait_until="networkidle")

        # Ensure Easy Mode is active
        easy_btn = page.locator("#easyModeBtn")
        if easy_btn.count() > 0:
            easy_btn.click()
            page.wait_for_timeout(300)

        def set_easy_font(val):
            page.evaluate(
                """(v) => {
                    const el = document.getElementById('easyFontFamily');
                    el.value = v;
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                }""",
                val,
            )

        # 1. Select Georgia, Save, Reload
        set_easy_font("Georgia")
        page.wait_for_timeout(200)
        page.click("#saveBtn")
        page.wait_for_timeout(1200)
        page.reload(wait_until="networkidle")
        if easy_btn.count() > 0:
            easy_btn.click()
            page.wait_for_timeout(200)
        georgia_val = page.locator("#easyFontFamily").input_value()

        georgia_html, georgia_pdf, georgia_pdf_err = render_project_html_pdf(113, "georgia")

        # 2. Switch to Courier New, Save, Reload
        set_easy_font("Courier New")
        page.wait_for_timeout(200)
        page.click("#saveBtn")
        page.wait_for_timeout(1200)
        page.reload(wait_until="networkidle")
        if easy_btn.count() > 0:
            easy_btn.click()
            page.wait_for_timeout(200)
        courier_val = page.locator("#easyFontFamily").input_value()

        courier_html, courier_pdf, courier_pdf_err = render_project_html_pdf(113, "courier_new")

        # 3. Undo / Redo check
        set_easy_font("Georgia")
        page.wait_for_timeout(150)
        page.click("#undoBtn")
        page.wait_for_timeout(200)
        undo_val = page.locator("#easyFontFamily").input_value()
        page.click("#redoBtn")
        page.wait_for_timeout(200)
        redo_val = page.locator("#easyFontFamily").input_value()

        page.screenshot(path=str(EV_DIR / "editor_j18b3f4.png"), full_page=False)
        browser.close()

    # CSS selector/declaration verification
    georgia_css_match = bool(re.search(r"<div[^>]*style='[^']*font-family:Georgia;[^']*'", georgia_html))
    courier_css_match = bool(re.search(r"<div[^>]*style='[^']*font-family:Courier New;[^']*'", courier_html))

    # 10-category regression check
    categories = [
        "invoice", "quotation", "sales_order", "customer_payment_receipt",
        "supplier_payment_receipt", "purchase_order", "credit_note",
        "debit_note", "delivery_challan", "transport_receipt"
    ]
    regression = {}
    for cat in categories:
        try:
            ctx = build_document_context(cat, source_model="order", source_id=1)
            regression[cat] = "PASS" if isinstance(ctx, dict) else "FAIL"
        except Exception as exc:
            regression[cat] = f"FAIL: {exc}"

    after_fin = get_financial_snapshot()
    fin_unchanged = (baseline_fin == after_fin)

    report = {
        "georgia_saved_val": georgia_val,
        "georgia_css_match": georgia_css_match,
        "georgia_has_945": "945.00" in georgia_html,
        "georgia_pdf_sig": georgia_pdf[:5].decode("latin1", errors="ignore"),
        "georgia_pdf_err": georgia_pdf_err,
        "courier_saved_val": courier_val,
        "courier_css_match": courier_css_match,
        "courier_has_945": "945.00" in courier_html,
        "courier_pdf_sig": courier_pdf[:5].decode("latin1", errors="ignore"),
        "courier_pdf_err": courier_pdf_err,
        "undo_val": undo_val,
        "redo_val": redo_val,
        "console_errors": console_errors,
        "regression": regression,
        "financial_unchanged": fin_unchanged,
    }
    (EV_DIR / "j18b3f4_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
