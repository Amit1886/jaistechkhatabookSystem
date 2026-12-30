import json
from playwright.sync_api import sync_playwright

out = {"console_errors": [], "failed_reqs": []}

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

    pg.goto("http://127.0.0.1:8766/company/communication/", wait_until="domcontentloaded")
    pg.locator('[data-bs-target="#newDirectChatModal"]').first.click()
    pg.wait_for_timeout(300)

    out["modal_visible"] = pg.locator("#newDirectChatModal").is_visible()
    out["filter_all"] = pg.locator("#cbFilterAll").is_visible()
    out["filter_fav"] = pg.locator("#cbFilterFav").is_visible()
    out["search_vis"] = pg.locator("#contactBookSearch").is_visible()
    out["contact_count"] = pg.locator("#contactBookList .contact-book-item").count()
    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\contact_book_24644_desktop.png", full_page=False)

    pg.set_viewport_size({"width": 390, "height": 844})
    pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\contact_book_24644_mobile.png", full_page=False)
    b.close()

print(json.dumps(out, indent=2))
