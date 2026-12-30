import os
from playwright.sync_api import sync_playwright

print("Attempting launch with chromium...")
with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
    )
    print("Browser launched successfully!")
    page = browser.new_page()
    page.set_content("<h1>Playwright Works!</h1>")
    print("Page content set.")
    os.makedirs("test_screenshots", exist_ok=True)
    page.screenshot(path="test_screenshots/test.png")
    print("Screenshot captured successfully!")
    browser.close()

