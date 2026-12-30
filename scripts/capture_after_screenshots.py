import os, sys, asyncio
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from playwright.async_api import async_playwright
from pathlib import Path

User = get_user_model()
u = User.objects.filter(is_superuser=True).first() or User.objects.get(id=1)
client = Client()
client.force_login(u)

artifact_dir = Path(r'C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09')

# 1. Main Dashboard After
resp = client.get('/accounts/dashboard/')
html_path = artifact_dir / 'after_dashboard.html'
html_path.write_text(resp.content.decode('utf-8', errors='replace'), encoding='utf-8')

# 2. Supplier Directory
resp_supp = client.get('/procurement/suppliers/')
supp_html = artifact_dir / 'after_supplier_list.html'
supp_html.write_text(resp_supp.content.decode('utf-8', errors='replace'), encoding='utf-8')

async def snap():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True)
        page = await b.new_page(viewport={'width': 1440, 'height': 900})

        # Capture Dashboard Full
        await page.goto(html_path.as_uri(), wait_until='networkidle')
        await page.wait_for_timeout(500)
        await page.screenshot(path=str(artifact_dir / 'after_dashboard_full.png'), full_page=True)
        print('Captured after_dashboard_full.png')

        # Capture Consolidated Command Center Close-up
        hub = page.locator('#procurement-supplier-master-hub')
        if await hub.count() > 0:
            await hub.scroll_into_view_if_needed()
            await page.wait_for_timeout(300)
            await hub.screenshot(path=str(artifact_dir / 'after_procurement_command_center.png'))
            print('Captured after_procurement_command_center.png')

        # Capture Quick Centers Slider with Supplier & Vendor Hub tile
        slider = page.locator('.smart-card:has-text("Quick Centers")')
        if await slider.count() > 0:
            await slider.scroll_into_view_if_needed()
            await page.wait_for_timeout(300)
            await slider.screenshot(path=str(artifact_dir / 'after_quick_centers_slider.png'))
            print('Captured after_quick_centers_slider.png')

        # Capture Sidebar Supplier & Vendor Menu
        sidebar = page.locator('#sidebar')
        if await sidebar.count() > 0:
            await sidebar.screenshot(path=str(artifact_dir / 'after_sidebar_navigation.png'))
            print('Captured after_sidebar_navigation.png')

        # Capture Supplier Directory
        await page.goto(supp_html.as_uri(), wait_until='networkidle')
        await page.wait_for_timeout(500)
        await page.screenshot(path=str(artifact_dir / 'after_supplier_directory.png'), full_page=True)
        print('Captured after_supplier_directory.png')

        await b.close()
        print('ALL AFTER SCREENSHOTS CAPTURED.')

loop = asyncio.ProactorEventLoop()
asyncio.set_event_loop(loop)
loop.run_until_complete(snap())
