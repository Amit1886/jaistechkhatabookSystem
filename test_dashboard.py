import asyncio
from playwright.async_api import async_playwright

async def test_dashboard():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()
        
        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        
        failed_requests = []
        page.on("requestfailed", lambda req: failed_requests.append(f"{req.url} - {req.failure}"))
        
        http_status = None
        page.on("response", lambda resp: setattr(page, '_last_response_status', resp.status) if resp.url == page.url else None)
        
        print("Testing login...")
        await page.goto("http://127.0.0.1:8080/accounts/login/?next=/enterprise/enterprise-dashboard-hub")
        await page.wait_for_load_state("networkidle")
        
        # Check if we need to login
        print(f"Login page title: {await page.title()}")
        print(f"Login page URL: {page.url}")
        
        # Try different username field selectors
        username_field = None
        for selector in ['input[name="username"]', 'input[name="login"]', 'input[type="text"]', 'input[id*="user"]']:
            if await page.locator(selector).count() > 0:
                username_field = selector
                break
        
        if username_field:
            print(f"Found username field: {username_field}")
            print("Logging in...")
            await page.fill(username_field, "admin")
            await page.fill('input[name="password"]', "admin")
            await page.click('button[type="submit"], input[type="submit"]')
            await page.wait_for_load_state("networkidle")
        else:
            print("No username field found!")
        
        print("Navigating to dashboard...")
        await page.goto("http://127.0.0.1:8080/enterprise/enterprise-dashboard-hub")
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(500)
        http_status = getattr(page, '_last_response_status', None)
        print(f"HTTP Status: {http_status if http_status else 'N/A'}")
        
        # Check page content
        content = await page.content()
        print(f"Page loaded, content length: {len(content)}")
        print(f"Page title: {await page.title()}")
        print(f"Page URL: {page.url}")
        
        # Print first 2000 chars of content for debugging
        try:
            print(f"Content preview: {content[:2000]}")
        except UnicodeEncodeError:
            print(f"Content preview: [Unicode encoding error - skipping preview]")
        
        # Check for key elements
        checks = {
            "dashboard_shell": await page.locator(".container-fluid").count() > 0,
            "sidebar": await page.locator(".sidebar, #sidebar, [class*='sidebar']").count() > 0,
            "topbar": await page.locator(".topbar, #topbar, [class*='topbar'], header").count() > 0,
            "footer": await page.locator("footer, .footer, [class*='footer']").count() > 0,
            "crm_overview_cards": await page.locator("text=CRM Overview").count() > 0,
            "customers_section": await page.locator("text=Customers").count() > 0,
            "deals_section": await page.locator("text=Recent Deals").count() > 0,
            "pipelines_section": await page.locator("text=Sales Pipelines").count() > 0,
            "empty_customers": await page.locator("text=No customers yet").count() > 0,
            "empty_deals": await page.locator("text=No deals yet").count() > 0,
            "empty_pipelines": await page.locator("text=No active pipelines yet").count() > 0,
        }
        
        print("\n--- Element Checks ---")
        for check, result in checks.items():
            print(f"  {check}: {'PASS' if result else 'FAIL'}")
        
        print(f"\n--- Console Errors ({len(console_errors)}) ---")
        for err in console_errors:
            print(f"  {err}")
        
        print(f"\n--- Failed Requests ({len(failed_requests)}) ---")
        for req in failed_requests:
            print(f"  {req}")
        
        # Check statistics cards
        stats = await page.locator(".display-6").all_text_contents()
        print(f"\n--- Statistics Cards ---")
        for stat in stats:
            print(f"  {stat.strip()}")
        
        # Responsive tests
        viewports = [
            {"width": 1440, "height": 900, "name": "1440x900"},
            {"width": 1280, "height": 800, "name": "1280x800"},
            {"width": 1024, "height": 768, "name": "1024x768"},
            {"width": 820, "height": 1180, "name": "820x1180"},
            {"width": 390, "height": 844, "name": "390x844"},
            {"width": 320, "height": 700, "name": "320x700"},
        ]
        
        print("\n--- Responsive Tests ---")
        for vp in viewports:
            await page.set_viewport_size({"width": vp["width"], "height": vp["height"]})
            await page.wait_for_timeout(500)
            
            # Check for horizontal overflow
            body_width = await page.evaluate("document.body.scrollWidth")
            viewport_width = vp["width"]
            has_overflow = body_width > viewport_width + 20  # small tolerance
            
            print(f"  {vp['name']}: body_width={body_width}, viewport={viewport_width}, overflow={'YES' if has_overflow else 'NO'}")
        
        await browser.close()

if __name__ == "__main__":
    result = asyncio.run(test_dashboard())