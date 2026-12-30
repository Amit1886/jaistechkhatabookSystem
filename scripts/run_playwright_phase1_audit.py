import os
import sys
import django
from decimal import Decimal
from pathlib import Path

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Prepare screenshots output dir
SCREENSHOT_DIR = BASE_DIR / "_appdata" / "screenshots" / "supplier_master_p1"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

# Set Django environment
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from khataapp.models import Party
from commerce.models import Product
from procurement.models import SupplierProduct, SupplierProductPriceSlab
from playwright.sync_api import sync_playwright

User = get_user_model()

def setup_demo_data():
    owner = User.objects.filter(username="audit_owner_p1").first()
    if not owner:
        owner = User.objects.create_user(
            username="audit_owner_p1",
            email="audit_owner_p1@example.com",
            password="Password@123",
            is_staff=True
        )
    else:
        owner.set_password("Password@123")
        owner.save()

    sup1 = Party.objects.filter(owner=owner, name="Apex Industrial Suppliers").first()
    if not sup1:
        sup1 = Party.objects.create(
            owner=owner,
            name="Apex Industrial Suppliers",
            mobile="9876500111",
            party_type="supplier",
            address="Sector 62, Phase 8 Industrial Hub"
        )

    sup2 = Party.objects.filter(owner=owner, name="Zenith Steel & Tools").first()
    if not sup2:
        sup2 = Party.objects.create(
            owner=owner,
            name="Zenith Steel & Tools",
            mobile="9876500222",
            party_type="supplier",
            address="Plot 44, Metal Processing Park"
        )

    prod = Product.objects.filter(owner=owner, sku="GALV-PIPE-3IN").first()
    if not prod:
        prod = Product.objects.create(
            owner=owner,
            name="Galvanized Pipe 3-inch 6m",
            sku="GALV-PIPE-3IN",
            price=Decimal("2500.00")
        )

    sp1, _ = SupplierProduct.objects.get_or_create(
        owner=owner,
        supplier=sup1,
        product=prod,
        defaults={
            "price": Decimal("2200.00"),
            "moq": 10,
            "delivery_days": 2,
            "supplier_sku": "APX-GP-3IN",
            "credit_days": 45,
            "is_preferred": True,
            "currency": "INR",
            "tax_inclusive": True,
            "freight_charges": Decimal("250.00")
        }
    )

    sp2, _ = SupplierProduct.objects.get_or_create(
        owner=owner,
        supplier=sup2,
        product=prod,
        defaults={
            "price": Decimal("2150.00"),
            "moq": 25,
            "delivery_days": 5,
            "supplier_sku": "ZNT-GP-3",
            "credit_days": 15,
            "is_preferred": False,
            "currency": "INR",
            "tax_inclusive": False,
            "freight_charges": Decimal("500.00")
        }
    )

    if not sp1.price_slabs.exists():
        SupplierProductPriceSlab.objects.create(supplier_product=sp1, min_quantity=1, max_quantity=20, price=Decimal("2200.00"))
        SupplierProductPriceSlab.objects.create(supplier_product=sp1, min_quantity=21, max_quantity=50, price=Decimal("2100.00"))
        SupplierProductPriceSlab.objects.create(supplier_product=sp1, min_quantity=51, max_quantity=None, price=Decimal("2000.00"))

    return owner, prod

def render_and_capture_p1():
    owner, prod = setup_demo_data()
    print(f"Setup test data for owner={owner.username}, product={prod.name}")

    client = Client()
    client.force_login(owner)

    urls = {
        "mapping_page": "/procurement/supplier-products/",
        "comparison_page": f"/procurement/compare/?product_id={prod.id}"
    }

    pages_html = {}
    for name, path in urls.items():
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"
        pages_html[name] = resp.content.decode("utf-8")
        print(f"Rendered {name} (HTTP {resp.status_code}, {len(pages_html[name])} bytes)")

    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})

        # 1. Supplier Product Mapping Desktop & Mobile
        page.set_content(pages_html["mapping_page"], wait_until="domcontentloaded")
        shot_map_d = SCREENSHOT_DIR / "01_supplier_product_mapping_desktop.png"
        page.screenshot(path=str(shot_map_d), full_page=True)
        results["mapping_desktop"] = str(shot_map_d)

        page.set_viewport_size({"width": 375, "height": 667})
        shot_map_m = SCREENSHOT_DIR / "01_supplier_product_mapping_mobile.png"
        page.screenshot(path=str(shot_map_m), full_page=True)
        results["mapping_mobile"] = str(shot_map_m)

        # 2. Supplier Price Comparison Matrix Desktop & Mobile
        page.set_viewport_size({"width": 1280, "height": 800})
        page.set_content(pages_html["comparison_page"], wait_until="domcontentloaded")
        shot_comp_d = SCREENSHOT_DIR / "02_supplier_price_comparison_desktop.png"
        page.screenshot(path=str(shot_comp_d), full_page=True)
        results["comparison_desktop"] = str(shot_comp_d)

        page.set_viewport_size({"width": 375, "height": 667})
        shot_comp_m = SCREENSHOT_DIR / "02_supplier_price_comparison_mobile.png"
        page.screenshot(path=str(shot_comp_m), full_page=True)
        results["comparison_mobile"] = str(shot_comp_m)

        browser.close()

    print("\n--- Playwright Phase 1 Verification Results ---")
    for k, v in results.items():
        print(f"{k}: {v}")
    return results

if __name__ == "__main__":
    render_and_capture_p1()
