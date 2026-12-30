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
out["before_perms_json"] = json.loads(
    db("from django.contrib.auth import get_user_model; u5=get_user_model().objects.get(id=5); print(json.dumps(u5.permissions_json or {}))")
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
    pg.locator('[data-bs-target="#pane-access"]').first.focus()
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(300)

    cb = pg.locator('input[name^="perm__"]').first
    cb.focus()
    pg.keyboard.press("Space")
    pg.wait_for_timeout(150)
    out["kb_quick_setup_shown"] = pg.locator("#rbacReviewPanel").is_visible()
    pg.keyboard.press("Space")
    pg.wait_for_timeout(150)
    out["kb_quick_setup_reverted_hidden"] = not pg.locator("#rbacReviewPanel").is_visible()

    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24620_desktop.png", full_page=False)

    for w, h in [(1280, 800), (768, 1024), (390, 844)]:
        pg.set_viewport_size({"width": w, "height": h})
        ov = pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
        out["responsive"][f"{w}x{h}"] = {"visible": pg.locator("#unifiedAccessOverview").is_visible(), "no_overflow": ov}

    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24620_mobile.png", full_page=False)
    b.close()

out["after_perms_json"] = json.loads(
    db("from django.contrib.auth import get_user_model; u5=get_user_model().objects.get(id=5); print(json.dumps(u5.permissions_json or {}))")
)

print(json.dumps(out, indent=2))
