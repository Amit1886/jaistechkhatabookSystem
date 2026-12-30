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
        
        # Get the style element content
        styles = await page.evaluate('''() => {
            const styleEl = document.querySelector('style');
            if (styleEl) {
                return styleEl.textContent;
            }
            return 'NO STYLE TAG';
        }''')
        
        # Check for media query
        if 'right: 0' in styles:
            print('Found "right: 0" in styles')
        else:
            print('NOT FOUND: "right: 0"')
            
        if '@media (max-width: 480px)' in styles:
            print('Found 480px media query')
        else:
            print('NOT FOUND: 480px media query')
            
        # Print relevant portion
        idx = styles.find('.weather-details {')
        if idx >= 0:
            print('Weather details rule:', styles[idx:idx+200])
        
        await browser.close()

asyncio.run(test())