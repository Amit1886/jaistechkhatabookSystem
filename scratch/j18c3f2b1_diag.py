import os
import sys
import json
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
F2B1_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18C3_Evidence_20261229_202803\F2B1_20261230_112809")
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

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_cookies([{"name": "sessionid", "value": session_id, "domain": "127.0.0.1", "path": "/"}])
        page = ctx.new_page()

        page.goto("http://127.0.0.1:8792/studio/templates/?type=designs", wait_until="networkidle")

        dom_info = page.evaluate("""() => {
            const btn = document.querySelector('.assign-tpl-btn');
            if (!btn) return { exists: false };
            const r = btn.getBoundingClientRect();
            const cs = getComputedStyle(btn);
            const hoverParent = btn.closest('.gallery-card-hover');
            const hcs = hoverParent ? getComputedStyle(hoverParent) : null;
            const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            return {
                exists: true,
                outerHTML: btn.outerHTML,
                rect: { x: r.x, y: r.y, w: r.width, h: r.height },
                btnDisplay: cs.display,
                btnVisibility: cs.visibility,
                btnOpacity: cs.opacity,
                btnPointerEvents: cs.pointerEvents,
                hoverParentOpacity: hcs ? hcs.opacity : null,
                hoverParentPointerEvents: hcs ? hcs.pointerEvents : null,
                hitTag: hit ? hit.tagName : null,
                hitClass: hit ? hit.className : null,
                modalCount: document.querySelectorAll('#unifiedAssignModal').length,
            };
        }""")

        # Instrument click on document
        page.evaluate("""() => {
            window.__f2b1_clicks = [];
            document.addEventListener('click', (e) => {
                window.__f2b1_clicks.push({
                    targetTag: e.target.tagName,
                    targetClass: e.target.className,
                    closestAssign: !!e.target.closest('.assign-tpl-btn'),
                });
            }, true);
        }""")

        # Real mouse click at button center
        if dom_info.get("exists") and dom_info["rect"]["w"] > 0:
            cx = dom_info["rect"]["x"] + dom_info["rect"]["w"] / 2
            cy = dom_info["rect"]["y"] + dom_info["rect"]["h"] / 2
            page.mouse.click(cx, cy)
            page.wait_for_timeout(500)

        after_mouse = page.evaluate("""() => ({
            clicks: window.__f2b1_clicks,
            modalDisplay: document.getElementById('unifiedAssignModal') ? getComputedStyle(document.getElementById('unifiedAssignModal')).display : null,
            modalClass: document.getElementById('unifiedAssignModal') ? document.getElementById('unifiedAssignModal').className : null,
        })""")
        page.screenshot(path=str(F2B1_DIR / "f2b1_desktop.png"))
        browser.close()

    report = {
        "f2b1_dir": str(F2B1_DIR),
        "dom_info": dom_info,
        "after_mouse": after_mouse,
    }
    (F2B1_DIR / "j18c3f2b1_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
