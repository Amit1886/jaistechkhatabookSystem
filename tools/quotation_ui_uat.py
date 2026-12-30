"""Local, isolated-browser UAT for the quotation approval path.

Runs only against the disposable test-settings server started for UAT. It never
activates a WhatsApp, mail, or SMS URI; it records their rendered href values.
"""
from pathlib import Path

from playwright.sync_api import sync_playwright


BASE = "http://127.0.0.1:8080"
OUT = Path(__file__).resolve().parent.parent / "BILLENTRA_SMART_UI_UAT"
OUT.mkdir(exist_ok=True)


def shot(page, name, width, height):
    page.set_viewport_size({"width": width, "height": height})
    page.screenshot(path=str(OUT / name), full_page=True)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        headless=True,
    )
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.goto(f"{BASE}/accounts/login/", wait_until="networkidle")
    username = page.locator('input[name="username"]')
    if username.count() == 0:
        username = page.locator('input[name="login"]')
    username.fill("uat-quotation-owner")
    page.locator('input[type="password"]').fill("UatBrowserOnly-2026")
    page.locator('button[type="submit"], input[type="submit"]').first.click()
    page.wait_for_load_state("networkidle")

    page.goto(f"{BASE}/commerce/quotations/4/", wait_until="networkidle")
    assert "Approve internally" in page.content(), "approval button was not rendered"
    share_hrefs = {
        "whatsapp": page.locator('a:has-text("Share WhatsApp")').get_attribute("href"),
        "email": page.locator('a:has-text("Share Email")').get_attribute("href"),
        "sms": page.locator('a:has-text("Share SMS")').get_attribute("href"),
    }
    assert share_hrefs["whatsapp"].startswith("https://wa.me/"), "WhatsApp share link missing"
    assert share_hrefs["email"].startswith("mailto:"), "Email share link missing"
    assert share_hrefs["sms"].startswith("sms:"), "SMS share link missing"
    shot(page, "01-quotation-desktop.png", 1440, 1000)
    shot(page, "02-quotation-tablet.png", 768, 1024)
    shot(page, "03-quotation-mobile.png", 390, 844)

    page.set_viewport_size({"width": 1440, "height": 1000})
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator('button:has-text("Approve internally")').click()
    page.wait_for_load_state("networkidle")
    assert "Convert to Order" in page.content(), "convert action was not rendered after approval"
    shot(page, "04-approved-quotation-desktop.png", 1440, 1000)

    page.locator('a:has-text("Convert to Order")').click()
    page.wait_for_load_state("networkidle")
    assert "Save & Skip" in page.content(), "conversion form did not open"
    shot(page, "05-conversion-form-desktop.png", 1440, 1000)
    shot(page, "06-conversion-form-tablet.png", 768, 1024)
    shot(page, "07-conversion-form-mobile.png", 390, 844)

    page.set_viewport_size({"width": 1440, "height": 1000})
    page.locator('button[name="skip_print_share"]').click()
    page.wait_for_load_state("networkidle")
    assert "Source quotation" in page.content(), "saved order detail did not retain source quotation"
    shot(page, "08-order-detail-desktop.png", 1440, 1000)
    shot(page, "09-order-detail-tablet.png", 768, 1024)
    shot(page, "10-order-detail-mobile.png", 390, 844)

    page.goto(f"{BASE}/commerce/quotations/4/print/", wait_until="networkidle")
    assert "UAT Browser Product" in page.content(), "print preview lacks synthetic line item"
    shot(page, "11-quotation-print-preview.png", 1440, 1000)

    page.goto(f"{BASE}/superadmin/commerce/quotation/", wait_until="networkidle")
    assert "UAT Browser Customer" in page.content(), "admin quotation list did not render"
    shot(page, "12-admin-quotation-list.png", 1440, 1000)
    page.locator('a:has-text("QTN-")').first.click()
    page.wait_for_load_state("networkidle")
    assert "Status Change Audit History" in page.content() or "Quotation audit logs" in page.content(), "admin audit history unavailable"
    shot(page, "13-admin-quotation-audit.png", 1440, 1000)
    browser.close()
