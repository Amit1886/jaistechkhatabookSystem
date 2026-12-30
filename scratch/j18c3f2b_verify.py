import os
import sys
import json
import hashlib
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
F2B_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18C3_Evidence_20261229_202803\F2B_20261229_203847")
sys.path.insert(0, ROOT)
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client
from django.db.models import Sum
from playwright.sync_api import sync_playwright

from content_studio.models import DesignTemplate, DesignProject
from printer_config.models import PrintTemplate
from orders.models import Order

User = get_user_model()


def snapshot():
    return {
        "dt_count": DesignTemplate.objects.count(),
        "dp_count": DesignProject.objects.count(),
        "pt_count": PrintTemplate.objects.count(),
        "order_count": Order.objects.count(),
        "order_total": str(Order.objects.aggregate(s=Sum("total_amount"))["s"] or 0),
    }


def main():
    before = snapshot()
    tpl_path = Path(ROOT) / "content_studio/templates/content_studio/template_list.html"
    sha_after = hashlib.sha256(tpl_path.read_bytes()).hexdigest().upper()

    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

    page_errors = []
    status_responses = []
    failed_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Desktop 1440x900
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        page = ctx.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("requestfailed", lambda req: failed_requests.append(f"{req.url}: {req.failure}"))
        page.on("response", lambda resp: status_responses.append({"url": resp.url, "status": resp.status}) if "unified-assignment/status" in resp.url else None)

        page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
        page.screenshot(path=str(F2B_DIR / "desktop_library.png"))

        page.locator(".assign-tpl-btn").first.click(force=True)
        page.wait_for_timeout(800)
        modal_visible = page.locator("#unifiedAssignModal").is_visible()
        status_text = page.locator("#assignCurrentStatusBox").text_content()
        option_count = page.locator("#assignTargetSelect option").count()
        ecom_label = page.locator("#assignTargetSelect option[value='ecommerce']").text_content()
        page.screenshot(path=str(F2B_DIR / "desktop_modal_open.png"))

        # Close via Close button
        closed_ok = False
        reopen_ok = False
        esc_closed_ok = False
        if modal_visible:
            page.click("#unifiedAssignCloseBtn")
            page.wait_for_timeout(200)
            closed_ok = not page.locator("#unifiedAssignModal").is_visible()

            # Reopen & close via Escape
            page.locator(".assign-tpl-btn").first.click(force=True)
            page.wait_for_timeout(400)
            reopen_ok = page.locator("#unifiedAssignModal").is_visible()
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            esc_closed_ok = not page.locator("#unifiedAssignModal").is_visible()

        # Mobile 390x844
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        m_ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        m_page = m_ctx.new_page()
        m_page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
        m_page.screenshot(path=str(F2B_DIR / "mobile_library.png"))
        m_page.locator(".assign-tpl-btn").first.click(force=True)
        m_page.wait_for_timeout(800)
        mobile_modal_visible = m_page.locator("#unifiedAssignModal").is_visible()
        mobile_status_text = m_page.locator("#assignCurrentStatusBox").text_content()
        m_page.screenshot(path=str(F2B_DIR / "mobile_modal_open.png"))
        browser.close()

    after = snapshot()
    report = {
        "f2b_dir": str(F2B_DIR),
        "sha256_after": sha_after,
        "modal_visible": modal_visible,
        "status_text": status_text,
        "option_count": option_count,
        "ecom_label": ecom_label,
        "closed_ok": closed_ok,
        "reopen_ok": reopen_ok,
        "esc_closed_ok": esc_closed_ok,
        "mobile_modal_visible": mobile_modal_visible,
        "mobile_status_text": mobile_status_text,
        "status_responses": status_responses,
        "page_errors": page_errors,
        "failed_requests": failed_requests,
        "integrity_unchanged": (before == after),
    }
    (F2B_DIR / "j18c3f2b_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
