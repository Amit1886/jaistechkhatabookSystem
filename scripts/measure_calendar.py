import asyncio
import os
from playwright.async_api import async_playwright

async def measure():
    file_path = os.path.abspath('calendar_local.html').replace('\\', '/')
    file_url = f'file:///{file_path}'
    print(f'Loading: {file_url}')
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1255, 'height': 685})
        await page.goto(file_url, wait_until='networkidle')
        
        selectors = [
            'html',
            'body',
            '.layout',
            '.sidebar',
            '.main-content',
            '.topbar',
            '.page-content',
            '.dashboard-wrap',
            '.calendar-page',
            '.calendar-card',
            '.calendar-grid'
        ]
        
        print('\n=== COMPUTED MEASUREMENTS AT 1255px VIEWPORT ===')
        for sel in selectors:
            elem = await page.query_selector(sel)
            if elem:
                box = await elem.bounding_box()
                styles = await page.evaluate(f'''() => {{
                    const el = document.querySelector("{sel}");
                    if (!el) return null;
                    const cs = window.getComputedStyle(el);
                    return {{
                        width: cs.width,
                        maxWidth: cs.maxWidth,
                        minWidth: cs.minWidth,
                        flex: cs.flex,
                        display: cs.display,
                        marginLeft: cs.marginLeft,
                        marginRight: cs.marginRight,
                        paddingLeft: cs.paddingLeft,
                        paddingRight: cs.paddingRight,
                        boxSizing: cs.boxSizing,
                        position: cs.position
                    }};
                }}''')
                print(f'\nElement: {sel}')
                if box:
                    print(f'  BoundingBox: x={box["x"]:.1f}, y={box["y"]:.1f}, w={box["width"]:.1f}, h={box["height"]:.1f}, right={box["x"] + box["width"]:.1f}')
                print(f'  Computed: {styles}')
            else:
                print(f'\nElement NOT FOUND: {sel}')
        
        await page.screenshot(path='reports/calendar_before_1255.png', full_page=True)
        print('\nSaved screenshot to reports/calendar_before_1255.png')
        await browser.close()

if __name__ == '__main__':
    asyncio.run(measure())
