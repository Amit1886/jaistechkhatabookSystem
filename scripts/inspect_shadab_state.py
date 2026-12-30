import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.contrib.auth import get_user_model
from vendors.models import Vendor
from commerce.models import Product as CommerceProduct
from products.models import Product as CatalogProduct
from storefront.models import VendorProductListing

User = get_user_model()
u = User.objects.filter(username__icontains='shadab').first()
print(f"User: {u} (ID: {getattr(u, 'id', None)})")

if u:
    v = Vendor.objects.filter(owner=u).first()
    print(f"Vendor: {v} (Subdomain: {getattr(v, 'subdomain', None)}, Primary WH: {getattr(v, 'primary_warehouse_id', None)})")
    
    cp_qs = CommerceProduct.objects.filter(owner=u)
    print(f"CommerceProduct count for {u}: {cp_qs.count()}")
    for cp in cp_qs[:10]:
        print(f"  - CP ID: {cp.id}, SKU: {cp.sku}, Name: {cp.name}, Price: {cp.price}, Stock: {cp.stock}, HSN: {cp.hsn_code}, GST: {cp.gst_rate}, Unit: {cp.unit}")
        
    if v:
        listings = VendorProductListing.objects.filter(vendor=v)
        print(f"VendorProductListing count for {v}: {listings.count()}")
        for l in listings[:10]:
            print(f"  - Listing ID: {l.id}, Catalog Prod: {l.product.name} (SKU: {l.product.sku}), Online: {l.is_online}")

print(f"Total CatalogProduct count: {CatalogProduct.objects.count()}")
