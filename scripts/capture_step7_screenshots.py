import os
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import django
from pathlib import Path
from decimal import Decimal

# Setup Django
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from commerce.models import Product, Warehouse
from khataapp.models import Party
from procurement.models import (
    SupplierProduct,
    SupplierComparisonSnapshot,
    ReplenishmentProposal,
)
from procurement.supplier_rate_comparison_service import SupplierRateComparisonService
from playwright.async_api import async_playwright

User = get_user_model()
tenant = User.objects.filter(is_superuser=True).first() or User.objects.get(id=1)

# Ensure tenant has product and multi-supplier rates for visual capture
prod = Product.objects.filter(owner=tenant).first()
if not prod:
    prod = Product.objects.create(
        owner=tenant,
        name="Precision Industrial Servo 500W",
        sku="SERVO-500W",
        price=Decimal("1200.00"),
        gst_rate=Decimal("18.00"),
    )

sup1, _ = Party.objects.get_or_create(
    owner=tenant,
    name="Apex Motion Technologies",
    defaults={"party_type": "supplier", "gst": "09APEX1234F1Z1", "mobile": "9812345670"}
)
sup2, _ = Party.objects.get_or_create(
    owner=tenant,
    name="Global Servo Logistics",
    defaults={"party_type": "supplier", "gst": "09GLOB5678F1Z2", "mobile": "9812345671"}
)
sup3, _ = Party.objects.get_or_create(
    owner=tenant,
    name="Delta Motion Corp",
    defaults={"party_type": "supplier", "gst": "", "mobile": "9812345672"}
)

sp1, _ = SupplierProduct.objects.update_or_create(
    owner=tenant, supplier=sup1, product=prod,
    defaults={"price": Decimal("1100.00"), "moq": 5, "delivery_days": 3, "freight_charges": Decimal("250.00"), "is_preferred": True, "is_active": True}
)
sp2, _ = SupplierProduct.objects.update_or_create(
    owner=tenant, supplier=sup2, product=prod,
    defaults={"price": Decimal("1050.00"), "moq": 15, "delivery_days": 5, "freight_charges": Decimal("400.00"), "is_preferred": False, "is_active": True}
)

# Run rate comparison to generate a fresh snapshot
SupplierRateComparisonService.compare_rates_for_product(
    owner=tenant,
    product=prod,
    requested_quantity=Decimal("10.000"),
    save_snapshot=True,
)

prop = ReplenishmentProposal.objects.filter(owner=tenant, is_active=True).first()

artifact_dir = Path(r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09")

client = Client()
client.force_login(tenant)

# 1. Main Dashboard HTML
resp1 = client.get("/accounts/dashboard/")
html1_path = artifact_dir / "step7_dashboard_rate_intelligence.html"
html1_path.write_text(resp1.content.decode("utf-8", errors="replace"), encoding="utf-8")
print(f"Wrote {html1_path}")

# 2. Rate Comparison Workspace HTML
resp2 = client.get(f"/procurement/compare-rates/?product_id={prod.id}&qty=10")
html2_path = artifact_dir / "step7_rate_comparison_workspace.html"
html2_path.write_text(resp2.content.decode("utf-8", errors="replace"), encoding="utf-8")
print(f"Wrote {html2_path}")

# 3. Snapshot Detail HTML
snap = SupplierComparisonSnapshot.objects.filter(owner=tenant, product=prod).order_by("-created_at").first()
html3_path = None
if snap:
    resp3 = client.get(f"/procurement/compare-rates/snapshots/{snap.snapshot_code}/")
    html3_path = artifact_dir / "step7_comparison_snapshot_detail.html"
    html3_path.write_text(resp3.content.decode("utf-8", errors="replace"), encoding="utf-8")
    print(f"Wrote {html3_path}")

async def capture_screenshots():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        # Desktop Viewport
        page = await browser.new_page(viewport={"width": 1400, "height": 900})

        # Capture 1: Main Dashboard with Supplier Rate Intelligence
        await page.goto(html1_path.as_uri(), wait_until="networkidle")
        img1_path = artifact_dir / "step7_dashboard_rate_intelligence.png"
        await page.screenshot(path=str(img1_path), full_page=True)
        print(f"Captured {img1_path}")

        # Capture 2: Comparison Workspace Desktop
        await page.goto(html2_path.as_uri(), wait_until="networkidle")
        img2_path = artifact_dir / "step7_rate_comparison_workspace.png"
        await page.screenshot(path=str(img2_path), full_page=True)
        print(f"Captured {img2_path}")

        # Capture 3: Snapshot Detail
        if html3_path:
            await page.goto(html3_path.as_uri(), wait_until="networkidle")
            img3_path = artifact_dir / "step7_comparison_snapshot_detail.png"
            await page.screenshot(path=str(img3_path), full_page=True)
            print(f"Captured {img3_path}")

        # Capture 4: Mobile Responsive Viewport (390x844)
        mobile_page = await browser.new_page(viewport={"width": 390, "height": 844})
        await mobile_page.goto(html2_path.as_uri(), wait_until="networkidle")
        img4_path = artifact_dir / "step7_rate_comparison_mobile.png"
        await mobile_page.screenshot(path=str(img4_path), full_page=True)
        print(f"Captured {img4_path}")

        await browser.close()

if __name__ == "__main__":
    loop = asyncio.ProactorEventLoop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(capture_screenshots())
    print("Step 7 Playwright screenshots captured successfully.")
