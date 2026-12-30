import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\urls.py")
content = p.read_text(encoding="utf-8")

target = '    path("warehouses/<int:pk>/delete/", views.warehouse_delete, name="warehouse_delete"),\n'

new_routes = '''    path("warehouses/<int:pk>/delete/", views.warehouse_delete, name="warehouse_delete"),
    path("warehouses/groups/", views.warehouse_group_list, name="warehouse_group_list"),
    path("inventory/units/", views.unit_list, name="unit_list"),
    path("inventory/unit-conversions/", views.unit_conversion_list, name="unit_conversion_list"),
    path("inventory/unit-conversions/new/", views.unit_conversion_create, name="unit_conversion_create"),
    path("inventory/unit-conversions/<int:pk>/edit/", views.unit_conversion_edit, name="unit_conversion_edit"),
    path("inventory/unit-conversions/<int:pk>/delete/", views.unit_conversion_delete, name="unit_conversion_delete"),
'''

if target in content:
    content = content.replace(target, new_routes)
    p.write_text(content, encoding="utf-8")
    print("Successfully added new routes to commerce/urls.py")
else:
    print("Target not found in commerce/urls.py")

