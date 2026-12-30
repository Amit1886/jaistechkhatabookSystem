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

    info = pg.evaluate("""() => {
        const els = Array.from(document.querySelectorAll('#rbacSave'));
        const card = document.getElementById('rbacCard');
        return {
            count: els.length,
            els: els.map(e => ({
                type: e.type,
                text: e.innerText.trim(),
                disabled: e.disabled,
                formAction: e.closest('form') ? e.closest('form').getAttribute('action') : null
            })),
            bulkUrl: card ? card.getAttribute('data-bulk-url') : null
        };
    }""")
    b.close()

print(json.dumps(info, indent=2))
