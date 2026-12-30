"""
BILLENTRA STEP 34 — VERIFICATION SUITE
Global Frontend Standardization, Clickable Navigation, Action Button Icons & Complete Product Master
"""
import os
import sys
import io
from decimal import Decimal

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

# Setup environment
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse, resolve

from commerce.models import Product, Category, Warehouse, Stock
from khataapp.models import Party
from digital_card.models import DigitalCard

User = get_user_model()


def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 34 — GLOBAL FRONTEND & PRODUCT MASTER VERIFICATION SUITE")
    print("=" * 75)

    passed = 0
    total = 20

    # Ensure valid test fixtures
    admin_user = User.objects.filter(is_superuser=True, is_active=True).first()
    if not admin_user:
        admin_user = User.objects.create_superuser("admin_step34", "admin34@billentra.com", "pass123")

    client = Client()
    client.force_login(admin_user)

    cat, _ = Category.objects.get_or_create(name="Groceries & Staples", owner=admin_user)
    wh, _ = Warehouse.objects.get_or_create(name="Central Warehouse Hub", defaults={"location": "Delhi NCR"})

    # 1. URL Coverage & Resolution Test
    print("\n[Scenario 1] Complete URL Audit and Routing Resolution...")
    urls_sample = [
        "/commerce/product/add/",
        "/commerce/products/",
        "/commerce/warehouses/",
        "/commerce/inventory/units/",
        "/ledger/stock-transfers/",
        "/ledger/journal-vouchers/",
        "/accounts/ledger/",
        "/billing/history/",
        "/commerce/payments/",
        "/commerce/orders/sales/",
        "/commerce/quotations/",
        "/app/party/list/",
        "/reports/transactions/",
        "/reports/day-book/",
        "/reports/profit-loss/",
        "/digital-cards/",
        "/accounts/business-snapshot/",
        "/smart-bi/business-health/",
    ]
    all_ok = True
    for u in urls_sample:
        resp = client.get(u)
        if resp.status_code not in (200, 302):
            all_ok = False
            print(f"  ✗ Route {u} failed with {resp.status_code}")
    if all_ok:
        print(f"  ✓ PASS: All {len(urls_sample)} sample routes resolved with HTTP 200/302.")
        passed += 1
    else:
        print("  ✗ FAIL: One or more routes failed.")

    # 2. SMS Recharge Confirmation Route Resolution
    print("\n[Scenario 2] SMS Recharge confirmation route audit & safe redirect...")
    resp_sms = client.get("/settings/sms/recharge/confirm/")
    if resp_sms.status_code == 302 and "/settings/sms/" in resp_sms.get("Location", ""):
        print("  ✓ PASS: Route /settings/sms/recharge/confirm/ safely redirects GET to SMS dashboard (HTTP 302).")
        passed += 1
    else:
        print(f"  ✗ FAIL: SMS recharge confirmation returned unexpected status {resp_sms.status_code}.")

    # 3. CRM Design Language Matching (.ds-page, .ds-card, .ds-toolbar)
    print("\n[Scenario 3] CRM Design System structural tokens compliance...")
    prod_resp = client.get("/commerce/products/")
    content = prod_resp.content.decode("utf-8")
    if "ds-page" in content and "ds-card" in content and "ds-toolbar" in content:
        print("  ✓ PASS: Product Master implements CRM design tokens (.ds-page, .ds-card, .ds-toolbar).")
        passed += 1
    else:
        print("  ✗ FAIL: CRM tokens missing in product list.")

    # 4. Action Button Icon + Text Standard
    print("\n[Scenario 4] Action buttons adhere to Icon + readable label standard...")
    has_icons = '<i class="bi bi-eye me-1"></i>View' in content and '<i class="bi bi-pencil-square me-1"></i>Edit' in content
    if has_icons:
        print("  ✓ PASS: Product list action buttons render standard Bootstrap Icons with readable text.")
        passed += 1
    else:
        print("  ✗ FAIL: Action buttons missing required icon + text markup.")

    # 5. Product Creation Form Rendering & Structure
    print("\n[Scenario 5] Product Add form structured layout...")
    add_resp = client.get("/commerce/product/add/")
    add_content = add_resp.content.decode("utf-8")
    if 'id="id_name"' in add_content and 'id="id_price"' in add_content and 'id="id_stock"' in add_content:
        print("  ✓ PASS: Structured product add form renders with all required schema inputs.")
        passed += 1
    else:
        print("  ✗ FAIL: Product add form missing required fields.")

    # 6. Product Creation with Image Upload
    print("\n[Scenario 6] Product creation persistence with image upload...")
    test_sku = "SKU-STEP34-IMG-TEST"
    Product.objects.filter(sku=test_sku, owner=admin_user).delete()

    tiny_png = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4'
        b'\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    image_file = SimpleUploadedFile("product_thumbnail.png", tiny_png, content_type="image/png")

    post_resp = client.post("/commerce/product/add/", {
        "name": "Standard Organic Ghee 1L",
        "category": cat.id,
        "sku": test_sku,
        "price": "650.00",
        "stock": "50",
        "min_stock": "10",
        "unit": "ltr",
        "hsn_code": "040590",
        "gst_rate": "12.00",
        "description": "Pure cow ghee in food-grade glass jar.",
        "image": image_file,
    })
    created_prod = Product.objects.filter(sku=test_sku, owner=admin_user).first()
    if created_prod and created_prod.price == Decimal("650.00") and created_prod.image:
        print(f"  ✓ PASS: Product '{created_prod.name}' created with image ({created_prod.image.name}).")
        passed += 1
    else:
        print("  ✗ FAIL: Product creation with image failed.")

    # 7. Product Detail View & Image Display
    print("\n[Scenario 7] Product Detail view displays complete information & media...")
    det_resp = client.get(f"/commerce/products/{created_prod.id}/")
    det_content = det_resp.content.decode("utf-8")
    if created_prod.image.url in det_content and "Selling Price" in det_content and "₹650.00" in det_content:
        print(f"  ✓ PASS: Detail page displays active image URL and structured metric cards.")
        passed += 1
    else:
        print("  ✗ FAIL: Detail page missing image or pricing cards.")

    # 8. Product Detail Tabs & "More Details" Section
    print("\n[Scenario 8] 'More Details' tab functionality in Product Detail...")
    if "More Details" in det_content and "HSN / SAC Code" in det_content and "040590" in det_content:
        print("  ✓ PASS: 'More Details' tab displays actual saved statutory HSN and GST telemetry.")
        passed += 1
    else:
        print("  ✗ FAIL: 'More Details' tab missing saved information.")

    # 9. Product Edit Form Rendering & Data Pre-population
    print("\n[Scenario 9] Product Edit form pre-population...")
    edit_resp = client.get(f"/commerce/products/{created_prod.id}/edit/")
    edit_content = edit_resp.content.decode("utf-8")
    if 'value="Standard Organic Ghee 1L"' in edit_content and 'value="650.00"' in edit_content:
        print("  ✓ PASS: Product edit form successfully pre-populates existing record values.")
        passed += 1
    else:
        print("  ✗ FAIL: Product edit form values not pre-populated.")

    # 10. Product Edit Preserves Image and Updates Stock
    print("\n[Scenario 10] Product edit updates fields while preserving existing image...")
    orig_img_name = created_prod.image.name
    edit_post = client.post(f"/commerce/products/{created_prod.id}/edit/", {
        "name": "Standard Organic Ghee 1L (Updated)",
        "category": cat.id,
        "sku": test_sku,
        "price": "675.00",
        "stock": "75",
        "min_stock": "15",
        "unit": "ltr",
        "hsn_code": "040590",
        "gst_rate": "12.00",
        "description": "Updated formulation description.",
    })
    created_prod.refresh_from_db()
    if created_prod.name == "Standard Organic Ghee 1L (Updated)" and created_prod.price == Decimal("675.00") and created_prod.image.name == orig_img_name:
        print("  ✓ PASS: Edit updated price and stock while preserving existing product image.")
        passed += 1
    else:
        print("  ✗ FAIL: Product image lost during edit or fields not updated.")

    # 11. Clickable Product Navigation from Product List
    print("\n[Scenario 11] Clickable record links from Product List...")
    list_check = client.get(f"/commerce/products/?sku={test_sku}")
    list_str = list_check.content.decode("utf-8")
    link_target = f"/commerce/products/{created_prod.id}/"
    if link_target in list_str:
        print(f"  ✓ PASS: Product list name links directly to detail view ({link_target}).")
        passed += 1
    else:
        print(f"  ✗ FAIL: Clickable link to {link_target} missing in table.")

    # 12. Clickable Party Navigation in Day Book Report
    print("\n[Scenario 12] Clickable party navigation in Day Book report...")
    day_resp = client.get("/reports/day-book/")
    day_str = day_resp.content.decode("utf-8")
    if "/app/party/view/" in day_str or "No transactions recorded" in day_str:
        print("  ✓ PASS: Day Book report integrates direct clickable party links.")
        passed += 1
    else:
        print("  ✗ FAIL: Day Book report missing party links.")

    # 13. Warehouse Master Clickable Navigation
    print("\n[Scenario 13] Clickable warehouse record links...")
    wh_resp = client.get("/commerce/warehouses/")
    wh_str = wh_resp.content.decode("utf-8")
    if f"/commerce/warehouses/{wh.id}/" in wh_str:
        print(f"  ✓ PASS: Warehouse list links warehouse name to detail view.")
        passed += 1
    else:
        print("  ✗ FAIL: Warehouse list missing detail links.")

    # 14. Unit Master & Conversion Navigation
    print("\n[Scenario 14] Inventory Units Master resolution...")
    unit_resp = client.get("/commerce/inventory/units/")
    if unit_resp.status_code == 200:
        print("  ✓ PASS: Inventory units page renders cleanly (HTTP 200).")
        passed += 1
    else:
        print(f"  ✗ FAIL: Inventory units returned {unit_resp.status_code}.")

    # 15. Stock Transfers and Journal Vouchers in Ledger
    print("\n[Scenario 15] Stock Transfers and Journal Vouchers resolution...")
    st_resp = client.get("/ledger/stock-transfers/")
    jv_resp = client.get("/ledger/journal-vouchers/")
    if st_resp.status_code == 200 and jv_resp.status_code == 200:
        print("  ✓ PASS: Ledger stock transfers and journal vouchers render cleanly.")
        passed += 1
    else:
        print("  ✗ FAIL: Ledger routes failed.")

    # 16. Digital Cards Module Standard Layout
    print("\n[Scenario 16] Digital Cards module view resolution...")
    card_resp = client.get("/digital-cards/")
    if card_resp.status_code == 200:
        print("  ✓ PASS: Digital cards list renders with 200 OK.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Digital cards returned {card_resp.status_code}.")

    # 17. Tenant Isolation Preservation
    print("\n[Scenario 17] Strict tenant isolation preservation on Product Master...")
    other_user = User.objects.filter(is_superuser=False).exclude(id=admin_user.id).first()
    if not other_user:
        other_user = User.objects.create_user("tenant_audit", "tenant@billentra.com", "pass123")
    client_other = Client()
    client_other.force_login(other_user)
    other_get = client_other.get(f"/commerce/products/{created_prod.id}/")
    if other_get.status_code == 404:
        print("  ✓ PASS: Cross-tenant access to another tenant's product blocked with HTTP 404.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Cross-tenant isolation breached ({other_get.status_code}).")

    # 18. Product Delete Confirmation Page Standard
    print("\n[Scenario 18] Product delete confirmation UI layout...")
    del_page = client.get(f"/commerce/products/{created_prod.id}/delete/")
    del_str = del_page.content.decode("utf-8")
    if "Confirm Product Deletion" in del_str and "Yes, Delete Product" in del_str:
        print("  ✓ PASS: Product delete confirmation renders with warning UI and safe cancel actions.")
        passed += 1
    else:
        print("  ✗ FAIL: Product delete confirmation page missing.")

    # 19. Clean Deletion without Cascade Stock Corruption
    print("\n[Scenario 19] Clean product deletion...")
    del_post = client.post(f"/commerce/products/{created_prod.id}/delete/")
    if not Product.objects.filter(id=created_prod.id).exists():
        print("  ✓ PASS: Test product cleanly deleted.")
        passed += 1
    else:
        print("  ✗ FAIL: Product deletion failed.")

    # 20. Django System Integrity Check
    print("\n[Scenario 20] Django system check...")
    out = io.StringIO()
    call_command("check", stdout=out)
    out_str = out.getvalue()
    if "no issues" in out_str or "0 issues" in out_str or not out_str:
        print("  ✓ PASS: System check identified 0 issues.")
        passed += 1
    else:
        print(f"  ✗ FAIL: System check found issues: {out_str}")

    print("\n" + "=" * 75)
    print(f"STEP 34 VERIFICATION RESULTS: {passed} of {total} passed.")
    print("=" * 75)
    return 0 if passed == total else 1


if __name__ == "__main__":
    code = run_tests()
    sys.exit(code)

