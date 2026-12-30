import json
import subprocess
import sys
from playwright.sync_api import sync_playwright


def db(code):
    cmd = [
        sys.executable,
        "-c",
        f"import os, json, django; os.environ['DJANGO_SETTINGS_MODULE']='khatapro.local_ui_test_settings'; django.setup(); {code}",
    ]
    return subprocess.check_output(cmd, text=True).strip()


out = {"console_errors": [], "failed_reqs": [], "responsive": {}}
out["before_db"] = json.loads(
    db(
        "from django.contrib.auth import get_user_model; from billing.views import _rbac_payload; "
        "u5=get_user_model().objects.get(id=5); p=_rbac_payload(u5); "
        "row=next((r for r in p['rows'] if r['key']=='subuser_create'), None); "
        "print(json.dumps({'override': row['override_effect'] if row else None, 'effective': row['effective'] if row else None}))"
    )
)

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.on("console", lambda m: out["console_errors"].append(m.text) if m.type == "error" else None)
    pg.on("response", lambda r: out["failed_reqs"].append((r.url, r.status)) if r.status >= 400 else None)

    pg.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
    pg.locator("input[type=text], input[name=username], input[name=login]").first.fill("local_ui_admin")
    pg.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
    pg.locator("button[type=submit]").first.click()
    pg.wait_for_load_state("domcontentloaded")

    pg.goto("http://127.0.0.1:8766/billing/users/5/edit/", wait_until="domcontentloaded")
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)

    cyc = pg.locator('tr[data-rbac-row][data-key="subuser_create"] [data-rbac-cycle]').first
    out["ui_after_reload_1"] = cyc.inner_text().strip()
    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\rbac_24605_desktop.png", full_page=False)

    # Restore to None
    for _ in range(3):
        if "None" in cyc.inner_text():
            break
        cyc.click()
    if not pg.locator("#rbacSave").is_disabled():
        with pg.expect_response(lambda r: "/billing/users/5/edit/" in r.url and r.request.method == "POST") as resp:
            pg.locator("#rbacSave").click()
        out["restore_post_status"] = resp.value.status

    pg.reload(wait_until="domcontentloaded")
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)
    out["ui_after_restore_reload"] = pg.locator('tr[data-rbac-row][data-key="subuser_create"] [data-rbac-cycle]').first.inner_text().strip()

    for w, h in [(1280, 800), (768, 1024), (390, 844)]:
        pg.set_viewport_size({"width": w, "height": h})
        out["responsive"][f"{w}x{h}"] = pg.locator("#rbacCard").is_visible()
    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\rbac_24605_mobile.png", full_page=False)
    b.close()

out["after_restore_db"] = json.loads(
    db(
        "from django.contrib.auth import get_user_model; from billing.views import _rbac_payload; "
        "u5=get_user_model().objects.get(id=5); p=_rbac_payload(u5); "
        "row=next((r for r in p['rows'] if r['key']=='subuser_create'), None); "
        "print(json.dumps({'override': row['override_effect'] if row else None, 'effective': row['effective'] if row else None}))"
    )
)

print(json.dumps(out, indent=2))
