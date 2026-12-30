p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\core_settings\views.py'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

target = """    app, _ = AppSettings.objects.get_or_create(id=1)"""

replacement = """    from datetime import date
    app, _ = AppSettings.objects.get_or_create(
        id=1,
        defaults={
            "company_name": "Billentra Merchant",
            "currency_symbol": "₹",
            "financial_year_start": date(date.today().year, 4, 1),
        }
    )"""

assert target in c, "Target not found in core_settings/views.py"
c2 = c.replace(target, replacement, 1)

with open(p, 'w', encoding='utf-8') as f:
    f.write(c2)

print("SUCCESS: Updated AppSettings get_or_create with required financial_year_start")

