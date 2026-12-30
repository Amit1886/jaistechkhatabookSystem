import os, sys
import asyncio
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

EVIDENCE_DIR = BASE_DIR / "step73_7_browser_evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

async def capture_all():
    from playwright.async_api import async_playwright
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        # 1. Desktop context
        desktop_ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await desktop_ctx.new_page()
        
        # Login as Shadab
        await page.goto("http://127.0.0.1:8000/accounts/login/")
        await page.fill('input[name="username"]', "Shadab")
        await page.fill('input[name="password"]', "password")
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(1000)
        
        targets = [
            ("step73_7_desktop_connected_banking_hub.png", "http://127.0.0.1:8000/automation/bank-import/"),
            ("step73_7_desktop_reconciliation_center.png", "http://127.0.0.1:8000/automation/bank-import/reconcile/"),
            ("step73_7_desktop_brs_statement.png", "http://127.0.0.1:8000/automation/bank-import/brs/"),
            ("step73_7_desktop_opening_balances.png", "http://127.0.0.1:8000/automation/bank-import/opening-balances/"),
            ("step73_7_desktop_upload_center.png", "http://127.0.0.1:8000/automation/bank-import/upload/"),
        ]
        
        for fname, url in targets:
            await page.goto(url)
            await page.wait_for_timeout(1000)
            await page.screenshot(path=str(EVIDENCE_DIR / fname), full_page=True)
            print(f"Captured: {fname}")
            
        await desktop_ctx.close()
        
        # 2. Mobile context
        mobile_ctx = await browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
        page_m = await mobile_ctx.new_page()
        
        await page_m.goto("http://127.0.0.1:8000/accounts/login/")
        await page_m.fill('input[name="username"]', "Shadab")
        await page_m.fill('input[name="password"]', "password")
        await page_m.click('button[type="submit"]')
        await page_m.wait_for_timeout(1000)
        
        mobile_targets = [
            ("step73_7_mobile_reconciliation_center.png", "http://127.0.0.1:8000/automation/bank-import/reconcile/"),
            ("step73_7_mobile_brs_statement.png", "http://127.0.0.1:8000/automation/bank-import/brs/"),
        ]
        for fname, url in mobile_targets:
            await page_m.goto(url)
            await page_m.wait_for_timeout(1000)
            await page_m.screenshot(path=str(EVIDENCE_DIR / fname), full_page=True)
            print(f"Captured: {fname}")
            
        await mobile_ctx.close()
        await browser.close()
        print("=== ALL SCREENSHOTS CAPTURED SUCCESSFULLY ===")

if __name__ == "__main__":
    asyncio.run(capture_all())
