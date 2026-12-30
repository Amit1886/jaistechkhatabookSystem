import json
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
    pg.locator("input[type=text], input[name=username], input[name=login]").first.fill("local_ui_admin")
    pg.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
    pg.locator("button[type=submit]").first.click()
    pg.wait_for_load_state("domcontentloaded")

    pg.goto("http://127.0.0.1:8766/billing/users/5/edit/", wait_until="domcontentloaded")
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)

    reqs, resps, errs = [], [], []
    pg.on("request", lambda r: reqs.append((r.method, r.url)))
    pg.on("response", lambda r: resps.append((r.status, r.url)))
    pg.on("console", lambda m: errs.append((m.type, m.text)))

    row = pg.locator("tr[data-rbac-row]").first
    key = row.get_attribute("data-key")
    cyc = row.locator("[data-rbac-cycle]").first
    b_txt = cyc.inner_text().strip()
    cyc.click()
    a_txt = cyc.inner_text().strip()
    save_dis = pg.locator("#rbacSave").is_disabled()
    pg.locator("#rbacSave").click()
    pg.wait_for_timeout(2000)
    b.close()

print(json.dumps({
    "key": key,
    "before": b_txt,
    "after_click": a_txt,
    "save_disabled": save_dis,
    "reqs": reqs,
    "resps": resps,
    "console": errs,
}, indent=2))
