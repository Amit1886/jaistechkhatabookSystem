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

    # Find the tab-pane containing #rbacCard and click its trigger
    pane_id = pg.evaluate("""() => {
        const card = document.getElementById('rbacCard');
        const pane = card ? card.closest('.tab-pane') : null;
        return pane ? pane.id : null;
    }""")
    out["pane_id"] = pane_id
    if pane_id:
        trig = pg.locator(f'[data-bs-target="#{pane_id}"], a[href="#{pane_id}"]').first
        if trig.count() > 0:
            trig.click()
            pg.wait_for_timeout(300)

    out["rbac_visible"] = pg.locator("#rbacCard").is_visible()
    out["rbac_rows"] = pg.locator("tr[data-rbac-row]").count()
    out["controls"] = {
        "rbacRoleSelect": pg.locator("#rbacRoleSelect").is_visible(),
        "rbacApplyRole": pg.locator("#rbacApplyRole").is_visible(),
        "rbacSelectAll": pg.locator("#rbacSelectAll").is_visible(),
        "rbacClearSel": pg.locator("#rbacClearSel").is_visible(),
        "rbacSave": pg.locator("#rbacSave").is_visible(),
    }

    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\rbac_tab_desktop.png", full_page=False)

    # Toggle first row via cycle button, save, reload, and restore
    first_row = pg.locator("tr[data-rbac-row]").first
    if first_row.count() > 0 and out["rbac_visible"]:
        key = first_row.get_attribute("data-key")
        out["tested_key"] = key
        cycle_btn = first_row.locator("[data-rbac-cycle]").first
        before_txt = cycle_btn.inner_text().strip()
        cycle_btn.click()
        after_click_txt = cycle_btn.inner_text().strip()
        with pg.expect_response(lambda r: "/rbac/permissions/" in r.url and r.request.method == "POST") as resp1:
            pg.locator("#rbacSave").click()
        out["save_status"] = resp1.value.status

        pg.reload(wait_until="domcontentloaded")
        if pane_id:
            pg.locator(f'[data-bs-target="#{pane_id}"], a[href="#{pane_id}"]').first.click()
            pg.wait_for_timeout(300)
        persisted_txt = pg.locator(f'tr[data-rbac-row][data-key="{key}"] [data-rbac-cycle]').first.inner_text().strip()
        out["state_cycle"] = {"before": before_txt, "after_click": after_click_txt, "after_reload": persisted_txt}

        # Restore original state (cycle until back to before_txt, max 3 clicks)
        for _ in range(3):
            cur = pg.locator(f'tr[data-rbac-row][data-key="{key}"] [data-rbac-cycle]').first.inner_text().strip()
            if cur == before_txt:
                break
            pg.locator(f'tr[data-rbac-row][data-key="{key}"] [data-rbac-cycle]').first.click()
        if not pg.locator("#rbacSave").is_disabled():
            with pg.expect_response(lambda r: "/rbac/permissions/" in r.url and r.request.method == "POST") as resp2:
                pg.locator("#rbacSave").click()
            out["restore_status"] = resp2.value.status

    for w, h in [(1280, 800), (768, 1024), (390, 844)]:
        pg.set_viewport_size({"width": w, "height": h})
        out["responsive"][f"{w}x{h}"] = pg.locator("#rbacCard").is_visible()
    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\rbac_tab_mobile.png", full_page=False)
    b.close()

print(json.dumps(out, indent=2))
