p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\core_settings\views.py'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

target = """    company = CompanySettings.objects.first()
    ui = UISettings.objects.first()
    app = AppSettings.objects.first()"""

replacement = """    company, _ = CompanySettings.objects.get_or_create(id=1, defaults={"company_name": "Billentra Merchant"})
    ui, _ = UISettings.objects.get_or_create(id=1, defaults={"primary_color": "#0f766e", "secondary_color": "#6366f1", "theme_mode": "light", "sidebar_position": "left"})
    app, _ = AppSettings.objects.get_or_create(id=1)"""

assert target in c, "Target not found in core_settings/views.py"
c2 = c.replace(target, replacement, 1)

with open(p, 'w', encoding='utf-8') as f:
    f.write(c2)

print("SUCCESS: Updated settings_dashboard to get_or_create settings objects")

