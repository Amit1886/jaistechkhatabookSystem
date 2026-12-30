from playwright.sync_api import sync_playwright

try:
    with sync_playwright() as p:
        print("Playwright launched successfully.")
        browser = p.chromium.launch(headless=True)
        print("Chromium browser launched successfully.")
        page = browser.new_page()
        page.set_content("<h1>Test Playwright</h1>")
        print("Page title:", page.title())
        browser.close()
        print("Browser test passed!")
except Exception as e:
    print(f"Error testing playwright: {type(e).__name__}: {e}")
