import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\storefront\urls.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

target = """    path("<slug:subdomain>/vendor/products/", store_views.vendor_products, name="vendor-products"),
    path("<slug:subdomain>/vendor/products/bulk/", store_views.vendor_products_bulk_import, name="vendor-products-bulk-import"),
    path("<slug:subdomain>/vendor/products/<int:listing_id>/", store_views.vendor_product_edit, name="vendor-product-edit"),"""

replacement = """    path("<slug:subdomain>/vendor/products/", store_views.vendor_products, name="vendor-products"),
    path("<slug:subdomain>/vendor/products/new/", store_views.vendor_product_create, name="vendor-product-create"),
    path("<slug:subdomain>/vendor/products/bulk/", store_views.vendor_products_bulk_import, name="vendor-products-bulk-import"),
    path("<slug:subdomain>/vendor/products/<int:listing_id>/", store_views.vendor_product_detail, name="vendor-product-detail"),
    path("<slug:subdomain>/vendor/products/<int:listing_id>/edit/", store_views.vendor_product_edit, name="vendor-product-edit"),
    path("<slug:subdomain>/vendor/products/<int:listing_id>/delete/", store_views.vendor_product_delete, name="vendor-product-delete"),"""

if target in text:
    text = text.replace(target, replacement, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("storefront/urls.py updated successfully.")
else:
    print("target not found in storefront/urls.py")

