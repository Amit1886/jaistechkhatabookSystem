import os
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import django
from pathlib import Path

# Setup Django
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from procurement.models import ReplenishmentProposal
from playwright.async_api import async_playwright

User = get_user_model()
tenant = User.objects.filter(username="Shadab").first() or User.objects.first()

artifact_dir = Path(r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09")

client = Client()
client.force_login(tenant)

# 1. Replenishment Center HTML
resp1 = client.get("/procurement/replenishment/")
html1_path = artifact_dir / "step6_replenishment_center.html"
html1_path.write_text(resp1.content.decode("utf-8", errors="replace"), encoding="utf-8")
print(f"Wrote {html1_path}")

# 2. Proposal Detail HTML
prop = ReplenishmentProposal.objects.filter(owner=tenant).first()
if not prop:
    prop = ReplenishmentProposal.objects.first()

html2_path = None
if prop:
    resp2 = client.get(f"/procurement/replenishment/proposals/{prop.id}/")
    html2_path = artifact_dir / "step6_proposal_detail.html"
    html2_path.write_text(resp2.content.decode("utf-8", errors="replace"), encoding="utf-8")
    print(f"Wrote {html2_path}")

# 3. Dashboard HTML
resp3 = client.get("/accounts/dashboard/")
html3_path = artifact_dir / "step6_dashboard_replenishment_hub.html"
html3_path.write_text(resp3.content.decode("utf-8", errors="replace"), encoding="utf-8")
print(f"Wrote {html3_path}")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1400, "height": 900})
        
        # Screenshot 1
        await page.goto(html1_path.as_uri(), wait_until="networkidle")
        img1_path = artifact_dir / "step6_replenishment_center.png"
        await page.screenshot(path=str(img1_path), full_page=True)
        print(f"Captured {img1_path}")

        # Screenshot 2
        if html2_path:
            await page.goto(html2_path.as_uri(), wait_until="networkidle")
            img2_path = artifact_dir / "step6_proposal_detail.png"
            await page.screenshot(path=str(img2_path), full_page=True)
            print(f"Captured {img2_path}")

        # Screenshot 3
        await page.goto(html3_path.as_uri(), wait_until="networkidle")
        img3_path = artifact_dir / "step6_dashboard_replenishment_hub.png"
        await page.screenshot(path=str(img3_path), full_page=True)
        print(f"Captured {img3_path}")

        await browser.close()

if __name__ == "__main__":
    loop = asyncio.ProactorEventLoop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(main())
    print("Playwright screenshots completed successfully.")
