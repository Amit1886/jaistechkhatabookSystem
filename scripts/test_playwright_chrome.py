from playwright.sync_api import sync_playwright
import os

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=True
        )
        page = browser.new_page()
        page.set_content("<h1 style='color:blue;'>Playwright with Real Chrome</h1>")
        out_path = "scripts/playwright_chrome_test.png"
        page.screenshot(path=out_path)
        print("Playwright launched real Chrome successfully! Screenshot bytes:", os.path.getsize(out_path))
        browser.close()
except Exception as e:
    print(f"Playwright error: {e}")

