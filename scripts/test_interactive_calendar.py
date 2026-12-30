import asyncio
import os
from playwright.async_api import async_playwright

async def test_interactive():
    file_path = os.path.abspath('calendar_local.html').replace('\\', '/')
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={'width': 1255, 'height': 685})
        await page.goto(f'file:///{file_path}', wait_until='networkidle')
        
        # Test navigation buttons
        prev_btn = await page.query_selector('.calendar-nav-btn[title="Previous month"]')
        next_btn = await page.query_selector('.calendar-nav-btn[title="Next month"]')
        today_btn = await page.query_selector('.calendar-today-btn')
        print('Prev btn exists:', prev_btn is not None)
        print('Next btn exists:', next_btn is not None)
        print('Today btn exists:', today_btn is not None)
        
        # Test day click opens modal
        day_btn = await page.query_selector('.calendar-day:not(.calendar-day-empty)')
        print('Found day cell:', day_btn is not None)
        if day_btn:
            await day_btn.click()
            modal = await page.query_selector('#calendarDayModal')
            is_visible = await modal.is_visible()
            print('Modal visible after day click:', is_visible)
            
            # Close modal
            close_btn = await page.query_selector('#calendarDayModal button')
            if close_btn:
                await close_btn.click()
                is_visible_after = await modal.is_visible()
                print('Modal closed after clicking close:', not is_visible_after)
                
        await b.close()

if __name__ == '__main__':
    asyncio.run(test_interactive())

