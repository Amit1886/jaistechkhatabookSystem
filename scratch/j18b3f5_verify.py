import os
import sys
import json
from io import BytesIO
from pathlib import Path
from datetime import datetime

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
EV_DIR = Path(rf"C:\Users\hp\AppData\Local\Temp\Billentra_J18B3F5_Evidence_{TS}")
EV_DIR.mkdir(parents=True, exist_ok=True)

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

from content_studio.models import DesignProject, DesignElement, DesignVersion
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


def render_html_pdf(adapter, ctx, prefix):
    html_str, _ = adapter.render_html(ctx)
    (EV_DIR / f"{prefix}.html").write_text(html_str, encoding="utf-8")
    pdf_buf = BytesIO()
    err = pisa.CreatePDF(html_str, dest=pdf_buf).err
    pdf_bytes = pdf_buf.getvalue()
    (EV_DIR / f"{prefix}.pdf").write_bytes(pdf_bytes)
    return html_str, pdf_bytes, err


def main():
    baseline_fin = get_financial_snapshot()
    (EV_DIR / "financial_baseline.json").write_text(json.dumps(baseline_fin, indent=2), encoding="utf-8")

    project = DesignProject.objects.get(id=113)
    elements = list(DesignElement.objects.filter(project=project).order_by("z_index", "id"))
    versions = list(DesignVersion.objects.filter(project=project).order_by("-version_number", "-id"))

    versions_info = [
        {
            "id": v.id,
            "version_number": v.version_number,
            "note": v.note,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v in versions[:10]
    ]

    pt = PrintTemplate.objects.filter(design_project=project).first() or PrintTemplate.objects.first()
    pt.design_project = project
    adapter = CanvasToPrintAdapter(pt)
    ctx = build_document_context("invoice", source_model="order", source_id=1)

    # Render current state (header & footer visible)
    vis_html, vis_pdf, vis_err = render_html_pdf(adapter, ctx, "header_footer_visible")

    # Check if any element has hidden/display:none handling in CanvasToPrintAdapter
    el_summary = [
        {
            "id": e.id,
            "type": e.element_type,
            "y": e.y,
            "content": (e.content or "")[:40],
            "style_display": (e.style or {}).get("display"),
            "is_visible": getattr(e, "is_visible", None),
        }
        for e in elements
    ]

    # Browser verification (read-only): Easy Mode, Pro Mode, Version History modal
    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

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
        page.goto("http://127.0.0.1:8792/studio/designs/113/editor/", wait_until="networkidle")

        # Easy Mode screenshot
        if page.locator("#easyModeBtn").count() > 0:
            page.click("#easyModeBtn")
            page.wait_for_timeout(300)
        page.screenshot(path=str(EV_DIR / "easy_mode.png"))

        # Pro Mode screenshot
        if page.locator("#proModeBtn").count() > 0:
            page.click("#proModeBtn")
            page.wait_for_timeout(300)
        page.screenshot(path=str(EV_DIR / "pro_mode.png"))

        # Version History modal screenshot
        vh_modal_visible = False
        if page.locator("#versionHistoryBtn").count() > 0:
            page.click("#versionHistoryBtn")
            page.wait_for_timeout(600)
            vh_modal_visible = page.locator("#versionHistoryModal").is_visible()
        page.screenshot(path=str(EV_DIR / "version_history.png"))
        browser.close()

    after_fin = get_financial_snapshot()
    report = {
        "ev_dir": str(EV_DIR),
        "project_id": 113,
        "element_count": len(elements),
        "elements": el_summary,
        "versions_count": len(versions),
        "versions": versions_info,
        "vh_modal_visible": vh_modal_visible,
        "vis_has_945": "945.00" in vis_html,
        "vis_pdf_sig": vis_pdf[:5].decode("latin1", errors="ignore"),
        "vis_pdf_err": vis_err,
        "financial_unchanged": (baseline_fin == after_fin),
        "financial_snapshot": after_fin,
    }
    (EV_DIR / "j18b3f5_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
