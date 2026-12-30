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


out = {"console_errors": [], "failed_reqs": []}
out["before_perms"] = json.loads(
    db("from django.contrib.auth import get_user_model; print(json.dumps(get_user_model().objects.get(id=5).permissions_json or {}))")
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

    cb = pg.locator('input[name="perm__portal.view_invoices"]').first
    cb.click()
    pg.wait_for_timeout(150)
    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24624_quick_setup_saved.png", full_page=False)

    with pg.expect_response(lambda r: "/billing/users/5/edit/" in r.url and r.request.method == "POST") as r1:
        pg.get_by_role("button", name="Save Changes").first.click()
    out["save_status"] = r1.value.status
    pg.wait_for_load_state("domcontentloaded")

    out["after_save_perms"] = json.loads(
        db("from django.contrib.auth import get_user_model; print(json.dumps(get_user_model().objects.get(id=5).permissions_json or {}))")
    )

    # Restore OFF
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)
    pg.locator('input[name="perm__portal.view_invoices"]').first.click()
    with pg.expect_response(lambda r: "/billing/users/5/edit/" in r.url and r.request.method == "POST") as r2:
        pg.get_by_role("button", name="Save Changes").first.click()
    out["restore_status"] = r2.value.status
    pg.wait_for_load_state("domcontentloaded")

    out["after_restore_perms"] = json.loads(
        db("from django.contrib.auth import get_user_model; print(json.dumps(get_user_model().objects.get(id=5).permissions_json or {}))")
    )

    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24624_quick_setup_restored.png", full_page=False)
    b.close()

print(json.dumps(out, indent=2))
