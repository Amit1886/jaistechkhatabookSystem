import asyncio
import os
from playwright.async_api import async_playwright

async def inspect():
    file_path = os.path.abspath('calendar_local.html').replace('\\', '/')
    file_url = f'file:///{file_path}'
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1255, 'height': 685})
        await page.goto(file_url, wait_until='networkidle')
        
        info = await page.evaluate('''() => {
            const layout = document.querySelector(".layout");
            const children = Array.from(layout.children).map(c => ({
                tag: c.tagName,
                className: c.className,
                position: window.getComputedStyle(c).position,
                width: window.getComputedStyle(c).width,
                boxWidth: c.getBoundingClientRect().width,
                marginLeft: window.getComputedStyle(c).marginLeft,
                marginRight: window.getComputedStyle(c).marginRight
            }));
            return {
                children: children
            };
        }''')
        print("Layout children:")
        for c in info['children']:
            print(" ", c)
        await browser.close()

if __name__ == '__main__':
    asyncio.run(inspect())
