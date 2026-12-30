import asyncio
import os
from playwright.async_api import async_playwright

viewports = [
    (1920, 1080),
    (1440, 900),
    (1366, 768),
    (1255, 685),
    (1024, 768),
    (768, 1024),
    (480, 800),
    (360, 640)
]

async def verify_all():
    file_path = os.path.abspath('calendar_local.html').replace('\\', '/')
    file_url = f'file:///{file_path}'
    
    os.makedirs('reports/screenshots', exist_ok=True)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        results = []
        
        for w, h in viewports:
            page = await browser.new_page(viewport={'width': w, 'height': h})
            await page.goto(file_url, wait_until='networkidle')
            
            # Check dimensions
            data = await page.evaluate('''() => {
                const mc = document.querySelector(".main-content");
                const cal = document.querySelector(".calendar-card");
                const grid = document.querySelector(".calendar-grid");
                const weekdays = Array.from(document.querySelectorAll(".calendar-weekday")).map(el => el.getBoundingClientRect().width);
                const scrollWidth = document.documentElement.scrollWidth;
                const clientWidth = document.documentElement.clientWidth;
                
                const mcBox = mc ? mc.getBoundingClientRect() : null;
                const calBox = cal ? cal.getBoundingClientRect() : null;
                
                return {
                    mcWidth: mcBox ? mcBox.width : 0,
                    calWidth: calBox ? calBox.width : 0,
                    calRight: calBox ? calBox.right : 0,
                    mcRight: mcBox ? mcBox.right : 0,
                    hasHorizontalScroll: scrollWidth > clientWidth + 1,
                    weekdays: weekdays
                };
            }''')
            
            ratio = (data['calWidth'] / data['mcWidth']) if data['mcWidth'] else 0
            
            shot_path = f'reports/screenshots/calendar_{w}x{h}.png'
            await page.screenshot(path=shot_path, full_page=False)
            
            # Save specific before/after designated files
            if (w, h) == (1255, 685):
                await page.screenshot(path='reports/calendar_after_1255.png', full_page=False)
            elif (w, h) == (1366, 768):
                await page.screenshot(path='reports/calendar_after_1366.png', full_page=False)
            elif (w, h) == (1920, 1080):
                await page.screenshot(path='reports/calendar_after_1920.png', full_page=False)
            elif (w, h) == (768, 1024):
                await page.screenshot(path='reports/calendar_after_768.png', full_page=False)
            elif (w, h) == (360, 640):
                await page.screenshot(path='reports/calendar_after_360.png', full_page=False)
                
            results.append({
                'viewport': f'{w}x{h}',
                'mcWidth': data['mcWidth'],
                'calWidth': data['calWidth'],
                'ratio': ratio,
                'hasHorizontalScroll': data['hasHorizontalScroll'],
                'weekdays': data['weekdays'][:3] # sample
            })
            await page.close()
            
        print("\n=== MULTI-VIEWPORT VERIFICATION RESULTS ===")
        for r in results:
            print(f"Viewport: {r['viewport']:<10} | MainContent: {r['mcWidth']:>7.1f}px | Calendar: {r['calWidth']:>7.1f}px | Ratio: {r['ratio']*100:>5.1f}% | Overflow: {r['hasHorizontalScroll']}")
            
        await browser.close()

if __name__ == '__main__':
    asyncio.run(verify_all())

