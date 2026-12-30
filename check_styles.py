import asyncio
from playwright.async_api import async_playwright

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        await page.set_viewport_size({'width': 390, 'height': 844})
        
        # Login first
        await page.goto('http://127.0.0.1:8080/accounts/login/')
        await page.fill('input[name="identifier"]', 'admin')
        await page.fill('input[name="password"]', 'admin123')
        await page.click('button[type="submit"]')
        
        # Wait and go to enterprise dashboard
        await page.wait_for_timeout(2000)
        await page.goto('http://127.0.0.1:8080/enterprise/enterprise-dashboard-hub')
        await page.wait_for_timeout(2000)
        print('Current URL:', page.url)
        
        # Check if weather-details exists
        style = await page.evaluate('''() => {
            const el = document.querySelector('.weather-details');
            if (!el) return 'NOT FOUND';
            const cs = getComputedStyle(el);
            return {
                width: cs.width,
                minWidth: cs.minWidth,
                maxWidth: cs.maxWidth,
                right: cs.right,
                left: cs.left,
                position: cs.position
            };
        }''')
        print('Computed style:', style)
        
        # Check body scrollWidth
        scroll = await page.evaluate('''() => {
            return {
                bodyScrollWidth: document.body.scrollWidth,
                bodyClientWidth: document.body.clientWidth,
                windowInnerWidth: window.innerWidth
            };
        }''')
        print('Scroll:', scroll)
        
        await browser.close()

asyncio.run(test())