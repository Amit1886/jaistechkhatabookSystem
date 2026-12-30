import os
import sys
import json
from io import BytesIO
from pathlib import Path
from datetime import datetime

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
EV_DIR = Path(rf"C:\Users\hp\AppData\Local\Temp\Billentra_J18B3F6_Evidence_{TS}")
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

from content_studio.models import DesignProject, DesignPage, DesignElement, DesignVersion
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


def render_html_pdf(project, ctx, prefix):
    pt = PrintTemplate.objects.filter(design_project_id=113).first() or PrintTemplate.objects.first()
    orig_dp = pt.design_project
    pt.design_project = project
    try:
        adapter = CanvasToPrintAdapter(pt)
        html_str, _ = adapter.render_html(ctx)
    finally:
        pt.design_project = orig_dp
    (EV_DIR / f"{prefix}.html").write_text(html_str, encoding="utf-8")
    pdf_buf = BytesIO()
    err = pisa.CreatePDF(html_str, dest=pdf_buf).err
    pdf_bytes = pdf_buf.getvalue()
    (EV_DIR / f"{prefix}.pdf").write_bytes(pdf_bytes)
    return html_str, pdf_bytes, err


def main():
    baseline_fin = get_financial_snapshot()
    (EV_DIR / "financial_baseline.json").write_text(json.dumps(baseline_fin, indent=2), encoding="utf-8")

    DesignProject.objects.filter(title__contains="[J18B3F6 Disposable]").delete()
    orig = DesignProject.objects.get(id=113)
    clone = DesignProject.objects.create(
        owner=orig.owner,
        title=f"{orig.title} [J18B3F6 Disposable]",
        width=orig.width,
        height=orig.height,
        background_color=orig.background_color,
    )
    for pg in DesignPage.objects.filter(project=orig).order_by("order", "id"):
        DesignPage.objects.create(
            project=clone,
            name=pg.name,
            width=pg.width,
            height=pg.height,
            order=pg.order,
            background_color=pg.background_color,
        )
    for el in DesignElement.objects.filter(project=orig).order_by("z_index", "id"):
        DesignElement.objects.create(
            project=clone,
            element_type=el.element_type,
            content=el.content,
            x=el.x,
            y=el.y,
            width=el.width,
            height=el.height,
            z_index=el.z_index,
            style=dict(el.style or {}),
        )
    v1 = DesignVersion.objects.filter(project=clone).first()

    ctx = build_document_context("invoice", source_model="order", source_id=1)
    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

    try:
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
            page.goto(f"http://127.0.0.1:8792/studio/designs/{clone.id}/editor/", wait_until="networkidle")

            if page.locator("#easyModeBtn").count() > 0:
                page.click("#easyModeBtn")
                page.wait_for_timeout(300)

            def set_checkbox(el_id, checked):
                page.evaluate(
                    """([id, val]) => {
                        const el = document.getElementById(id);
                        el.checked = val;
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                    }""",
                    [el_id, checked],
                )

            # 1. Header hidden test
            set_checkbox("easyShowHeader", False)
            page.wait_for_timeout(200)
            page.click("#saveBtn")
            page.wait_for_timeout(1200)
            page.reload(wait_until="networkidle")
            if page.locator("#easyModeBtn").count() > 0:
                page.click("#easyModeBtn")
                page.wait_for_timeout(200)
            header_hidden_checked = page.locator("#easyShowHeader").is_checked()
            hh_html, hh_pdf, hh_err = render_html_pdf(clone, ctx, "header_hidden")

            # 2. Footer hidden test (restore header, hide footer)
            set_checkbox("easyShowHeader", True)
            page.wait_for_timeout(150)
            set_checkbox("easyShowFooter", False)
            page.wait_for_timeout(200)
            page.click("#saveBtn")
            page.wait_for_timeout(1200)
            page.reload(wait_until="networkidle")
            if page.locator("#easyModeBtn").count() > 0:
                page.click("#easyModeBtn")
                page.wait_for_timeout(200)
            footer_hidden_checked = page.locator("#easyShowFooter").is_checked()
            fh_html, fh_pdf, fh_err = render_html_pdf(clone, ctx, "footer_hidden")

            # 3. Version History: ensure >= 2 versions, then restore v1
            v2 = DesignVersion.objects.create(
                project=clone,
                version_number="v2",
                note="Controlled change v2",
                snapshot={},
                created_by=orig.owner,
            )
            versions_count = DesignVersion.objects.filter(project=clone).count()
            rest_resp = client.post(f"/studio/designs/{clone.id}/versions/{v1.id}/restore/")
            rest_status = rest_resp.status_code

            page.reload(wait_until="networkidle")
            if page.locator("#easyModeBtn").count() > 0:
                page.click("#easyModeBtn")
                page.wait_for_timeout(250)
            page.screenshot(path=str(EV_DIR / "easy_mode.png"))
            if page.locator("#proModeBtn").count() > 0:
                page.click("#proModeBtn")
                page.wait_for_timeout(250)
            page.screenshot(path=str(EV_DIR / "pro_mode.png"))

            # 4. Undo/Redo regression
            if page.locator("#easyModeBtn").count() > 0:
                page.click("#easyModeBtn")
                page.wait_for_timeout(200)
            page.evaluate("""() => {
                const el = document.getElementById('easyFontFamily');
                el.value = 'Georgia';
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""")
            page.wait_for_timeout(150)
            page.click("#undoBtn")
            page.wait_for_timeout(150)
            undo_font = page.locator("#easyFontFamily").input_value()
            page.click("#redoBtn")
            page.wait_for_timeout(150)
            redo_font = page.locator("#easyFontFamily").input_value()

            browser.close()
    finally:
        clone_id = clone.id
        clone.delete()

    after_fin = get_financial_snapshot()
    report = {
        "ev_dir": str(EV_DIR),
        "orig_id": 113,
        "clone_id": clone_id,
        "clone_cleaned_up": not DesignProject.objects.filter(id=clone_id).exists(),
        "header_hidden_checked": header_hidden_checked,
        "header_hidden_pdf_sig": hh_pdf[:5].decode("latin1", errors="ignore"),
        "header_hidden_pdf_err": hh_err,
        "footer_hidden_checked": footer_hidden_checked,
        "footer_hidden_has_deliver_here": "DELIVER HERE" in fh_html,
        "footer_hidden_pdf_sig": fh_pdf[:5].decode("latin1", errors="ignore"),
        "footer_hidden_pdf_err": fh_err,
        "versions_count": versions_count,
        "restore_status": rest_status,
        "undo_font": undo_font,
        "redo_font": redo_font,
        "financial_unchanged": (baseline_fin == after_fin),
    }
    (EV_DIR / "j18b3f6_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
