import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\storefront\store_views.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

old_block = """    # Listing controls public visibility per vendor store.
    listing = VendorProductListing.objects.filter(vendor=vendor, product=product, is_online=True).first()
    if not listing and not getattr(product, "is_online", False):
        raise Http404("Product not available in this store")"""

new_block = """    # Listing controls public visibility per vendor store.
    # Strict tenant isolation: require active online listing belonging to this vendor.
    listing = VendorProductListing.objects.filter(vendor=vendor, product=product, is_online=True).first()
    if not listing:
        raise Http404("Product not available in this store")"""

if old_block in text:
    text = text.replace(old_block, new_block)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("store_product_detail tenant isolation patched successfully.")
else:
    print("old_block not found in store_views.py")

