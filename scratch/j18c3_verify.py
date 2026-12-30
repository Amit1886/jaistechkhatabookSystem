import os
import sys
import json
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
EV_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18C3_Evidence_20261229_202803")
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
    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

    # API status check
    status_resp = client.get("/studio/unified-assignment/status/?template_id=13")
    status_json = status_resp.json() if status_resp.status_code == 200 else {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Desktop
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        page = ctx.new_page()
        page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
        page.screenshot(path=str(EV_DIR / "desktop_library.png"))

        assign_btns = page.locator(".assign-tpl-btn").count()
        modal_visible = False
        if assign_btns > 0:
            page.locator(".assign-tpl-btn").first.click(force=True)
            page.wait_for_timeout(500)
            modal_visible = page.locator("#unifiedAssignModal").is_visible()
            page.screenshot(path=str(EV_DIR / "assign_modal.png"))

        # Mobile 390x844
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        m_ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        m_page = m_ctx.new_page()
        m_page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
        m_page.screenshot(path=str(EV_DIR / "mobile_library.png"))
        browser.close()

    after = snapshot()
    report = {
        "ev_dir": str(EV_DIR),
        "status_http": status_resp.status_code,
        "targets_returned": len(status_json.get("targets", {})),
        "assign_btn_count": assign_btns,
        "modal_visible": modal_visible,
        "integrity_unchanged": (before == after),
    }
    (EV_DIR / "j18c3_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
