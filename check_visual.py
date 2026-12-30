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
        await page.wait_for_timeout(2000)
        
        # Go to enterprise dashboard
        await page.goto('http://127.0.0.1:8080/enterprise/enterprise-dashboard-hub')
        await page.wait_for_timeout(2000)
        
        # Click weather toggle to open
        await page.click('.weather-toggle')
        await page.wait_for_timeout(500)
        
        # Check weather details position and visibility
        details = await page.evaluate('''() => {
            const el = document.querySelector('.weather-details');
            if (!el) return 'NOT FOUND';
            const rect = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            return {
                width: cs.width,
                left: rect.left,
                right: rect.right,
                top: rect.top,
                bottom: rect.bottom,
                visible: rect.left >= 0 && rect.right <= window.innerWidth
            };
        }''')
        print('Weather details:', details)
        
        # Check hourly chart scroll
        chart = await page.evaluate('''() => {
            const el = document.querySelector('#hourlyChart');
            if (!el) return 'NOT FOUND';
            return {
                scrollWidth: el.scrollWidth,
                clientWidth: el.clientWidth,
                scrollLeft: el.scrollLeft
            };
        }''')
        print('Hourly chart:', chart)
        
        # Take screenshot
        await page.screenshot(path='C:/temp/mobile_weather_open.png')
        print('Screenshot saved')
        
        await browser.close()

asyncio.run(test())