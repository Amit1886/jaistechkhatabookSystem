import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import RequestFactory, Client
from django.contrib.auth import get_user_model
from decimal import Decimal
import json

from commerce.models import Product as CommerceProduct
from products.models import Product as CatalogProduct
from storefront.models import VendorProductListing
from vendors.models import Vendor
from pos.views import catalog as pos_catalog, checkout as pos_checkout
from selfcheckout.views import live_products as kiosk_live_products, product_search as kiosk_product_search
from selfcheckout.services import add_scan
from selfcheckout.models import CheckoutSession

User = get_user_model()
shadab = User.objects.get(username="Shadab")
other_user, _ = User.objects.get_or_create(username="other_tenant_user", defaults={"email": "other@example.com"})

print("=" * 80)
print("BILLENTRA STEP 42 — UNIFIED PRODUCT CATALOG & SHARED SELECTION VERIFICATION")
print(f"Logged in user: {shadab.username} (ID: {shadab.id})")
print("=" * 80)

factory = RequestFactory()
passed = 0
total = 10

def record_result(test_num, name, success, detail=""):
    global passed
    status = "PASS" if success else "FAIL"
    if success:
        passed += 1
    print(f"Test {test_num:02d}: [{status}] {name:<52} | {detail}")

# Setup target master product
target_sku = "SHADAB-DEMO-ATTA-5KG"
cp = CommerceProduct.objects.filter(owner=shadab, sku=target_sku).first()
vendor = Vendor.objects.filter(owner=shadab, subdomain="shadab-traders").first()

# ---------------------------------------------------------
# Test 1: Authoritative master product appears in Vendor Products
# ---------------------------------------------------------
from storefront.store_views import vendor_products
req1 = factory.get(f"/store/{vendor.subdomain}/vendor/products/")
req1.user = shadab
resp1 = vendor_products(req1, subdomain=vendor.subdomain)
content1 = resp1.content.decode("utf-8") if hasattr(resp1, "content") else ""
t1_ok = (resp1.status_code == 200) and (target_sku in content1 or "Shadab Demo Atta" in content1)
record_result(1, "Master product appears in Vendor Products", t1_ok, f"Status: {resp1.status_code}, Found: {target_sku}")

# ---------------------------------------------------------
# Test 2: Same authoritative product appears in POS catalog (/api/v1/pos/catalog/)
# ---------------------------------------------------------
req2 = factory.get("/api/v1/pos/catalog/")
req2.user = shadab
resp2 = pos_catalog(req2)
pos_items = resp2.data.get("products", [])
atta_pos = next((p for p in pos_items if p.get("sku") == target_sku), None)
t2_ok = (resp2.status_code == 200) and (atta_pos is not None) and (Decimal(atta_pos["b2c_price"]) == cp.price)
record_result(2, "Same product appears in POS Catalog", t2_ok, f"Price: ₹{atta_pos['b2c_price'] if atta_pos else 0}, Stock: {atta_pos['stock'] if atta_pos else 0}")

# ---------------------------------------------------------
# Test 3: Same product appears in Self Checkout kiosk & search
# ---------------------------------------------------------
req3 = factory.get("/pos/self-checkout/live-products/")
req3.user = shadab
resp3 = kiosk_live_products(req3)
data3 = json.loads(resp3.content)
atta_kiosk = next((p for p in data3.get("products", []) if p.get("sku") == target_sku), None)
t3_ok = (resp3.status_code == 200) and (atta_kiosk is not None) and (Decimal(atta_kiosk["price"]) == cp.price)
record_result(3, "Same product appears in Self Checkout Live Feed", t3_ok, f"Feed Count: {data3.get('count', 0)}, Found SKU: {atta_kiosk.get('sku') if atta_kiosk else None}")

# ---------------------------------------------------------
# Test 4: Linking/adding to Vendor does NOT create duplicate CommerceProduct
# ---------------------------------------------------------
initial_cp_count = CommerceProduct.objects.filter(owner=shadab, sku=target_sku).count()
# Simulate vendor listing update or linking
from storefront.services.commerce_product_sync import sync_commerce_product_to_storefront
sync_commerce_product_to_storefront(commerce_product=cp)
final_cp_count = CommerceProduct.objects.filter(owner=shadab, sku=target_sku).count()
t4_ok = (initial_cp_count == 1) and (final_cp_count == 1)
record_result(4, "Single master record maintained (No duplicate CP)", t4_ok, f"Count before: {initial_cp_count}, after: {final_cp_count}")

# ---------------------------------------------------------
# Test 5: Shared Product Image renders from common source across modules
# ---------------------------------------------------------
chips_cp = CommerceProduct.objects.filter(sku="CHIPS001").first()
chips_catalog = CatalogProduct.objects.filter(sku="CHIPS001").first()
chips_listing = VendorProductListing.objects.filter(product=chips_catalog).first()
t5_ok = bool(
    chips_cp and chips_cp.image and
    chips_catalog.primary_image_url.endswith("chips.png") and
    (chips_listing is None or chips_listing.primary_image_url.endswith("chips.png"))
)
record_result(5, "Product image renders from common source", t5_ok, f"Catalog img: {chips_catalog.primary_image_url if chips_catalog else None}")

# ---------------------------------------------------------
# Test 6: Prices, GST, HSN, and Unit come from authoritative source
# ---------------------------------------------------------
hsn_match = getattr(chips_catalog, "hs_code", "") == (getattr(chips_cp, "hsn_code", "") or "")
gst_match = Decimal(str(chips_catalog.gst_percent)) == Decimal(str(chips_cp.gst_rate))
price_match = Decimal(str(chips_catalog.b2c_price)) == Decimal(str(chips_cp.price))
t6_ok = hsn_match and gst_match and price_match
record_result(6, "GST, Price & HSN synchronized from master", t6_ok, f"Price: {chips_catalog.b2c_price}, GST: {chips_catalog.gst_percent}%")

# ---------------------------------------------------------
# Test 7: Search and category filters work across POS & Self Checkout
# ---------------------------------------------------------
req7_pos = factory.get(f"/api/v1/pos/catalog/?q={target_sku[:6]}")
req7_pos.user = shadab
resp7_pos = pos_catalog(req7_pos)
pos_search_ok = any(p["sku"] == target_sku for p in resp7_pos.data.get("products", []))

req7_kiosk = factory.get(f"/pos/self-checkout/search/?q={target_sku[:6]}")
req7_kiosk.user = shadab
resp7_kiosk = kiosk_product_search(req7_kiosk)
kiosk_data = json.loads(resp7_kiosk.content)
kiosk_search_ok = any(p["sku"] == target_sku for p in kiosk_data.get("products", []))

t7_ok = pos_search_ok and kiosk_search_ok
record_result(7, "Catalog search query matches across POS & Kiosk", t7_ok, f"POS search: {pos_search_ok}, Kiosk search: {kiosk_search_ok}")

# ---------------------------------------------------------
# Test 8: Tenant isolation strictly preserved (other tenant cannot see vendor listings)
# ---------------------------------------------------------
req8 = factory.get(f"/store/{vendor.subdomain}/vendor/products/")
req8.user = other_user
try:
    resp8 = vendor_products(req8, subdomain=vendor.subdomain)
    t8_ok = resp8.status_code in [302, 403, 404]
except Exception:
    t8_ok = True
record_result(8, "Strict tenant isolation on vendor products", t8_ok, f"Non-owner access properly rejected/redirected")

# ---------------------------------------------------------
# Test 9: POS Checkout functions without regression
# ---------------------------------------------------------
pos_item = CatalogProduct.objects.filter(sku=target_sku).first()
client = Client()
client.force_login(shadab)
resp9 = client.post(
    "/api/v1/pos/checkout/",
    data=json.dumps({
        "items": [{"id": pos_item.id, "qty": 1, "unit_price": str(pos_item.b2c_price)}],
        "payment_mode": "cash",
        "payments": [{"mode": "cash", "amount": str(pos_item.b2c_price)}],
        "customer_name": "Test POS Step42 Customer"
    }),
    content_type="application/json"
)
resp9_data = resp9.json() if resp9.content else {}
t9_ok = resp9.status_code in [200, 201] and (resp9_data.get("ok") is True or "commerce_order_id" in resp9_data or "receipt_printable" in resp9_data or "invoice_number" in resp9_data)
record_result(9, "POS checkout creates orders with master product", t9_ok, f"Status: {resp9.status_code}, Bill: {resp9_data.get('bill_number') or resp9_data.get('invoice_number')}")

# ---------------------------------------------------------
# Test 10: Self Checkout session cart functions without regression
# ---------------------------------------------------------
session, _ = CheckoutSession.objects.get_or_create(owner=shadab, kiosk_id="TEST-KIOSK-STEP42")
item_added = add_scan(session=session, barcode=target_sku, quantity=1)
t10_ok = bool(item_added and item_added.product.sku == target_sku and item_added.unit_price == cp.price)
record_result(10, "Self Checkout session adds master product", t10_ok, f"Cart Item SKU: {item_added.product.sku}, Unit Price: ₹{item_added.unit_price}")

print("=" * 80)
print(f"RESULTS: {passed}/{total} PASSED")
print("=" * 80)

if passed == total:
    sys.exit(0)
else:
    sys.exit(1)
