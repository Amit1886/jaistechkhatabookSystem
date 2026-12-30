import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\urls.py")
content = p.read_text(encoding="utf-8")

target = '    path("inventory/unit-conversions/<int:pk>/delete/", views.unit_conversion_delete, name="unit_conversion_delete"),\n'

new_routes = '''    path("inventory/unit-conversions/<int:pk>/delete/", views.unit_conversion_delete, name="unit_conversion_delete"),

    # Smart Barcode Scanner & Fast POS Checkout (Step 33)
    path("sales/voucher/api/barcode-lookup/", views.barcode_lookup_api, name="voucher_barcode_lookup_api"),
    path("sales/voucher/api/settings/", views.scanner_billing_settings_api, name="voucher_scanner_settings_api"),
    path("sales/voucher/api/quick-payment/", views.quick_checkout_payment_api, name="voucher_quick_checkout_payment_api"),
'''

if target in content:
    content = content.replace(target, new_routes)
    p.write_text(content, encoding="utf-8")
    print("Registered Step 33 routes in commerce/urls.py")
else:
    print("Target pattern not found in commerce/urls.py")

