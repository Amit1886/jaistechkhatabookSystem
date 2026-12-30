import json
from playwright.sync_api import sync_playwright

out = {"console_errors": [], "failed_reqs": [], "responsive": {}}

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

    # 1. Quick Setup review + revert
    qcb = pg.locator('input[name^="perm__"]').first
    qcb.click()
    pg.wait_for_timeout(100)
    q_vis = pg.locator("#rbacReviewPanel").is_visible()
    qcb.click()
    pg.wait_for_timeout(100)
    q_rev = pg.locator("#rbacReviewPanel").is_visible()
    out["quick_setup_review"] = {"shown": q_vis, "hidden_on_revert": not q_rev}

    # 2. Features & Services review + revert
    fcb = pg.locator('input[name^="feature__"]').first
    fcb.click()
    pg.wait_for_timeout(100)
    f_vis = pg.locator("#rbacReviewPanel").is_visible()
    fcb.click()
    pg.wait_for_timeout(100)
    f_rev = pg.locator("#rbacReviewPanel").is_visible()
    out["features_review"] = {"shown": f_vis, "hidden_on_revert": not f_rev}

    # 3. Failed save (mocked 500) -> retry -> reload -> restore
    pg.locator('tr[data-rbac-row][data-key="subuser_create"] [data-rbac-cycle]').first.click()
    pg.wait_for_timeout(100)

    def fail_once(route):
        route.fulfill(status=500, content_type="application/json", body='{"success":false,"message":"Simulated 500"}')

    pg.route("**/rbac/bulk/", fail_once)
    pg.locator("#rbacSave").click()
    pg.wait_for_timeout(400)
    out["after_failed_save"] = {
        "alert_visible": pg.locator("#rbacAlert").is_visible(),
        "alert_text": pg.locator("#rbacAlert").inner_text().strip() if pg.locator("#rbacAlert").is_visible() else "",
        "save_still_enabled": not pg.locator("#rbacSave").is_disabled(),
    }
    pg.unroute("**/rbac/bulk/", fail_once)

    with pg.expect_response(lambda r: "/rbac/bulk/" in r.url and r.request.method == "POST") as r1:
        pg.locator("#rbacSave").click()
    out["retry_status"] = r1.value.status

    pg.reload(wait_until="domcontentloaded")
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)
    out["ui_after_retry_reload"] = pg.locator('tr[data-rbac-row][data-key="subuser_create"] [data-rbac-cycle]').first.inner_text().strip()

    # Restore Allow -> None
    cyc2 = pg.locator('tr[data-rbac-row][data-key="subuser_create"] [data-rbac-cycle]').first
    cyc2.click()
    cyc2.click()
    with pg.expect_response(lambda r: "/rbac/bulk/" in r.url and r.request.method == "POST") as r2:
        pg.locator("#rbacSave").click()
    out["restore_status"] = r2.value.status

    pg.reload(wait_until="domcontentloaded")
    pg.locator('[data-bs-target="#pane-access"]').first.click()
    pg.wait_for_timeout(300)
    out["ui_after_restore_reload"] = pg.locator('tr[data-rbac-row][data-key="subuser_create"] [data-rbac-cycle]').first.inner_text().strip()

    for w, h in [(1280, 800), (768, 1024), (390, 844)]:
        pg.set_viewport_size({"width": w, "height": h})
        ov = pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
        out["responsive"][f"{w}x{h}"] = {"visible": pg.locator("#unifiedAccessOverview").is_visible(), "no_overflow": ov}

    pg.keyboard.press("Tab")
    out["tab_focus_tag"] = pg.evaluate("() => document.activeElement?.tagName")
    b.close()

print(json.dumps(out, indent=2))
