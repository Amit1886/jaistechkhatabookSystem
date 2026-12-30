import json
from playwright.sync_api import sync_playwright

out = {"console_errors": [], "failed_reqs": [], "responsive": {}}

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.on("console", lambda m: out["console_errors"].append(m.text) if m.type == "error" else None)
    pg.on("response", lambda r: out["failed_reqs"].append((r.url, r.status)) if r.status >= 400 else None)

    r1 = pg.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
    out["login_status"] = r1.status if r1 else None
    pg.locator("input[type=text], input[name=username], input[name=login]").first.fill("local_ui_admin")
    pg.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
    pg.locator("button[type=submit]").first.click()
    pg.wait_for_load_state("domcontentloaded")

    r2 = pg.goto("http://127.0.0.1:8766/billing/users/5/edit/", wait_until="domcontentloaded")
    out["edit_status"] = r2.status if r2 else None
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)

    out["unified_visible"] = pg.locator("#unifiedAccessOverview").is_visible()
    out["unified_text"] = pg.locator("#unifiedAccessOverview").inner_text() if out["unified_visible"] else ""
    out["rbac_visible"] = pg.locator("#rbacCard").is_visible()
    out["rbac_rows"] = pg.locator("tr[data-rbac-row]").count()

    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\unified_access_24610_desktop.png", full_page=False)

    for w, h in [(1280, 800), (768, 1024), (390, 844)]:
        pg.set_viewport_size({"width": w, "height": h})
        ov = pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
        out["responsive"][f"{w}x{h}"] = {"visible": pg.locator("#unifiedAccessOverview").is_visible(), "no_overflow": ov}

    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\unified_access_24610_mobile.png", full_page=False)
    b.close()

print(json.dumps(out, indent=2))
