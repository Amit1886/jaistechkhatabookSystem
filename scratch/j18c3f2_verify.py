import os
import sys
import json
from pathlib import Path
from datetime import datetime

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
F2_DIR = Path(rf"C:\Users\hp\AppData\Local\Temp\Billentra_J18C3_Evidence_20261229_202803\F2_{TS}")
F2_DIR.mkdir(parents=True, exist_ok=True)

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

    console_errors = []
    failed_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Desktop 1440x900
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        page = ctx.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("requestfailed", lambda req: failed_requests.append(f"{req.url}: {req.failure}"))

        page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
        page.screenshot(path=str(F2_DIR / "desktop_library_live.png"))

        # Click Assign on first card
        page.locator(".assign-tpl-btn").first.click(force=True)
        page.wait_for_timeout(800)
        modal_visible = page.locator("#unifiedAssignModal").is_visible()
        option_count = page.locator("#assignTargetSelect option").count()
        ecom_label = page.locator("#assignTargetSelect option[value='ecommerce']").text_content()
        status_text = page.locator("#assignCurrentStatusBox").text_content()
        page.screenshot(path=str(F2_DIR / "assign_modal_live.png"))
        page.screenshot(path=str(F2_DIR / "assignment_status_live.png"))

        # Mobile 390x844
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        m_ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        m_page = m_ctx.new_page()
        m_page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
        m_page.screenshot(path=str(F2_DIR / "mobile_library_live.png"))
        m_page.locator(".assign-tpl-btn").first.click(force=True)
        m_page.wait_for_timeout(800)
        mobile_modal_visible = m_page.locator("#unifiedAssignModal").is_visible()
        m_page.screenshot(path=str(F2_DIR / "mobile_modal_live.png"))
        browser.close()

    after = snapshot()
    report = {
        "f2_dir": str(F2_DIR),
        "uat_task": "task-33018",
        "modal_visible": modal_visible,
        "option_count": option_count,
        "ecom_label": ecom_label,
        "status_text": status_text,
        "mobile_modal_visible": mobile_modal_visible,
        "console_errors_count": len(console_errors),
        "failed_requests_count": len(failed_requests),
        "integrity_unchanged": (before == after),
    }
    (F2_DIR / "j18c3f2_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
