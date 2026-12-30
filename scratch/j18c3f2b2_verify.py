import os
import sys
import json
import hashlib
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
F2B2_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18C3_Evidence_20261229_202803\F2B2_20261230_113158")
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


def test_viewport(browser, session_id, name, width, height):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
    page = ctx.new_page()
    page_errors = []
    status_responses = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("response", lambda resp: status_responses.append({"url": resp.url, "status": resp.status}) if "unified-assignment/status" in resp.url else None)

    page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")
    page.screenshot(path=str(F2B2_DIR / f"{name}_library.png"))

    btn = page.locator(".assign-tpl-btn").first
    btn.scroll_into_view_if_needed()
    hit_ok = page.evaluate("""() => {
        const b = document.querySelector('.assign-tpl-btn');
        const r = b.getBoundingClientRect();
        const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return !!(el && el.closest('.assign-tpl-btn'));
    }""")

    btn.click()
    page.wait_for_timeout(700)
    modal_visible = page.locator("#unifiedAssignModal").is_visible()
    status_text = page.locator("#assignCurrentStatusBox").text_content()
    option_count = page.locator("#assignTargetSelect option").count()
    ecom_label = page.locator("#assignTargetSelect option[value='ecommerce']").text_content()
    page.screenshot(path=str(F2B2_DIR / f"{name}_modal_open.png"))

    page.click("#unifiedAssignCloseBtn")
    page.wait_for_timeout(200)
    closed_ok = not page.locator("#unifiedAssignModal").is_visible()

    ctx.close()
    return {
        "hit_ok": hit_ok,
        "modal_visible": modal_visible,
        "status_text": status_text,
        "option_count": option_count,
        "ecom_label": ecom_label,
        "closed_ok": closed_ok,
        "status_responses": status_responses,
        "page_errors": page_errors,
    }


def main():
    before = snapshot()
    tpl_path = Path(ROOT) / "content_studio/templates/content_studio/template_list.html"
    sha_after = hashlib.sha256(tpl_path.read_bytes()).hexdigest().upper()

    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        desktop = test_viewport(browser, session_id, "desktop", 1440, 900)
        tablet = test_viewport(browser, session_id, "tablet", 768, 1024)
        mobile = test_viewport(browser, session_id, "mobile", 390, 844)
        browser.close()

    after = snapshot()
    report = {
        "f2b2_dir": str(F2B2_DIR),
        "sha256_after": sha_after,
        "desktop": desktop,
        "tablet": tablet,
        "mobile": mobile,
        "integrity_unchanged": (before == after),
    }
    (F2B2_DIR / "j18c3f2b2_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
