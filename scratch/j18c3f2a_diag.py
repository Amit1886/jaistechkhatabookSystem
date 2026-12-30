import os
import sys
import json
from pathlib import Path
from datetime import datetime

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
TS = datetime.now().strftime("%Y%m%d_%H%M%S")
F2A_DIR = Path(rf"C:\Users\hp\AppData\Local\Temp\Billentra_J18C3_Evidence_20261229_202803\F2A_{TS}")
F2A_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, ROOT)
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client
from playwright.sync_api import sync_playwright

User = get_user_model()


def main():
    user = User.objects.filter(username="uat_admin").first() or User.objects.filter(is_superuser=True).first()
    client = Client(HTTP_HOST="127.0.0.1")
    client.force_login(user)
    session_id = client.cookies["sessionid"].value

    console_errors = []
    page_errors = []
    status_requests = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        page = ctx.new_page()
        page.on("console", lambda msg: console_errors.append({"type": msg.type, "text": msg.text, "location": str(msg.location)}) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("response", lambda resp: status_requests.append({"url": resp.url, "status": resp.status}) if "unified-assignment" in resp.url else None)

        page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")

        env_info = page.evaluate("""() => ({
            hasBootstrap: typeof window.bootstrap,
            hasBootstrapModal: typeof (window.bootstrap && window.bootstrap.Modal),
            hasJQuery: typeof window.jQuery,
            hasJQueryModal: typeof (window.jQuery && window.jQuery.fn && window.jQuery.fn.modal),
            modalCount: document.querySelectorAll('#unifiedAssignModal').length,
            modalDisplay: document.getElementById('unifiedAssignModal') ? getComputedStyle(document.getElementById('unifiedAssignModal')).display : null,
            assignBtnCount: document.querySelectorAll('.assign-tpl-btn').length,
        })""")

        page.locator(".assign-tpl-btn").first.click(force=True)
        page.wait_for_timeout(1000)

        after_click = page.evaluate("""() => ({
            modalDisplay: document.getElementById('unifiedAssignModal') ? getComputedStyle(document.getElementById('unifiedAssignModal')).display : null,
            modalClass: document.getElementById('unifiedAssignModal') ? document.getElementById('unifiedAssignModal').className : null,
            statusText: document.getElementById('assignCurrentStatusBox') ? document.getElementById('assignCurrentStatusBox').textContent : null,
        })""")
        page.screenshot(path=str(F2A_DIR / "diag_desktop.png"))
        browser.close()

    report = {
        "f2a_dir": str(F2A_DIR),
        "env_info": env_info,
        "after_click": after_click,
        "status_requests": status_requests,
        "console_errors": console_errors,
        "page_errors": page_errors,
    }
    (F2A_DIR / "j18c3f2a_diag.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
