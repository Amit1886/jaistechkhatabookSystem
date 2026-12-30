import os
import sys
import time
from pathlib import Path

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Prepare screenshots output dir
SCREENSHOT_DIR = BASE_DIR / "_appdata" / "screenshots" / "po_audit"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

# Set Django environment
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from commerce.models import Order, OrderItem
from khataapp.models import Party
from billing.models import FeatureRegistry, UserFeatureOverride
from decimal import Decimal
from playwright.sync_api import sync_playwright

User = get_user_model()

def setup_test_data():
    owner = User.objects.filter(username="audit_owner_c3").first()
    if not owner:
        owner = User.objects.create_user(
            username="audit_owner_c3",
            email="audit_owner_c3@example.com",
            password="Password@123"
        )
    else:
        owner.set_password("Password@123")
        owner.save()

    feat_orders, _ = FeatureRegistry.objects.get_or_create(key="commerce.orders", defaults={"name": "Commerce Orders"})
    UserFeatureOverride.objects.get_or_create(user=owner, feature=feat_orders, defaults={"is_enabled": True})

    supplier = Party.objects.filter(owner=owner, party_type="supplier").first()
    if not supplier:
        supplier = Party.objects.create(
            owner=owner,
            name="Alpha Steel Mills",
            mobile="9876543210",
            party_type="supplier",
            address="Plot 10, Industrial Area"
        )

    po = Order.objects.filter(owner=owner, order_type="PURCHASE", status="pending").first()
    if not po:
        po = Order.objects.create(
            owner=owner,
            party=supplier,
            order_type="PURCHASE",
            status="pending",
            notes="Playwright Direct Audit PO"
        )
        OrderItem.objects.create(
            order=po,
            raw_name="Structural Steel Beams 10m",
            qty=Decimal("5"),
            price=Decimal("3000.00")
        )

    return owner, supplier, po

def render_html_and_capture():
    owner, supplier, po = setup_test_data()
    print(f"Setup test data for owner={owner.username}, PO ID={po.id}")

    client = Client()
    client.force_login(owner)

    # 1. Fetch rendered HTML via Django test client
    urls = {
        "po_list": "/commerce/orders/purchase/",
        "po_create": "/commerce/orders/purchase/create/",
        "po_detail": f"/commerce/orders/{po.id}/"
    }

    pages_html = {}
    for name, path in urls.items():
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"
        pages_html[name] = resp.content.decode("utf-8")
        print(f"Rendered {name} (HTTP {resp.status_code}, {len(pages_html[name])} bytes)")

    # Transition PO to confirmed before opening Playwright context to avoid async sync conflict
    Order.objects.filter(id=po.id).update(status="confirmed")
    resp_accepted = client.get(f"/commerce/orders/{po.id}/")
    pages_html["po_detail_accepted"] = resp_accepted.content.decode("utf-8")
    print(f"Rendered po_detail_accepted (HTTP {resp_accepted.status_code}, {len(pages_html['po_detail_accepted'])} bytes)")

    # 2. Launch Playwright Chromium and render full responsive pages directly
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 800})

        # Render & Screenshot PO List Desktop & Mobile
        page.set_content(pages_html["po_list"], wait_until="domcontentloaded")
        shot_list = SCREENSHOT_DIR / "01_po_list_desktop.png"
        page.screenshot(path=str(shot_list), full_page=True)
        results["po_list_desktop"] = str(shot_list)

        page.set_viewport_size({"width": 375, "height": 667})
        shot_list_m = SCREENSHOT_DIR / "01_po_list_mobile.png"
        page.screenshot(path=str(shot_list_m), full_page=True)
        results["po_list_mobile"] = str(shot_list_m)

        # Render & Screenshot PO Create Desktop & Mobile
        page.set_viewport_size({"width": 1280, "height": 800})
        page.set_content(pages_html["po_create"], wait_until="domcontentloaded")
        shot_create = SCREENSHOT_DIR / "02_po_create_desktop.png"
        page.screenshot(path=str(shot_create), full_page=True)
        results["po_create_desktop"] = str(shot_create)

        page.set_viewport_size({"width": 375, "height": 667})
        shot_create_m = SCREENSHOT_DIR / "02_po_create_mobile.png"
        page.screenshot(path=str(shot_create_m), full_page=True)
        results["po_create_mobile"] = str(shot_create_m)

        # Render & Screenshot PO Detail Desktop
        page.set_viewport_size({"width": 1280, "height": 800})
        page.set_content(pages_html["po_detail"], wait_until="domcontentloaded")
        shot_detail = SCREENSHOT_DIR / "03_po_detail_desktop.png"
        page.screenshot(path=str(shot_detail), full_page=True)
        results["po_detail_desktop"] = str(shot_detail)

        # Inspect POST Form and CSRF Token in DOM
        accept_form = page.locator(f'form[action*="/commerce/orders/{po.id}/accept/"]')
        has_accept_form = accept_form.count() > 0
        has_csrf = False
        if has_accept_form:
            csrf_elem = accept_form.locator('input[name="csrfmiddlewaretoken"]')
            has_csrf = csrf_elem.count() > 0

        results["has_accept_post_form"] = has_accept_form
        results["has_csrf_token"] = has_csrf
        print(f"PO Detail POST Form present: {has_accept_form}, CSRF Input present: {has_csrf}")

        # Render Accepted state
        page.set_content(pages_html["po_detail_accepted"], wait_until="domcontentloaded")
        shot_accepted = SCREENSHOT_DIR / "04_po_detail_accepted_desktop.png"
        page.screenshot(path=str(shot_accepted), full_page=True)
        results["po_detail_accepted_desktop"] = str(shot_accepted)

        browser.close()

    print("\n--- Playwright Verification Complete ---")
    for k, v in results.items():
        print(f"{k}: {v}")
    return results

if __name__ == "__main__":
    render_html_and_capture()
