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
        
        # Get all style tags
        styles = await page.evaluate('''() => {
            const styleTags = document.querySelectorAll('style');
            const results = [];
            for (const tag of styleTags) {
                results.push(tag.textContent);
            }
            return results;
        }''')
        
        for i, s in enumerate(styles):
            if 'weather-details' in s or 'weather-details' in s:
                print(f'Style tag {i} contains weather-details')
                # Find the media query section
                idx = s.find('@media')
                if idx >= 0:
                    print('Media query found at:', idx)
                    print(s[idx:idx+500])
                else:
                    print('No media query in this tag')
                break
        
        await browser.close()

asyncio.run(test())