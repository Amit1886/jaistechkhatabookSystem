import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

# Replace Product creation fixtures
old_fixtures = """p1, _ = Product.objects.get_or_create(
    owner=owner,
    sku="AUDIT-BAR-01",
    defaults={
        "name": "Audit Premium Chocolate",
        "barcode": "8901234567890",
        "price": Decimal("150.00"),
        "stock": 100,
        "gst_rate": Decimal("18.00"),
    }
)

p2, _ = Product.objects.get_or_create(
    owner=owner,
    sku="AUDIT-BAR-02",
    defaults={
        "name": "Audit Mineral Water 1L",
        "barcode": "8909876543210",
        "price": Decimal("20.00"),
        "stock": 50,
        "gst_rate": Decimal("0.00"),
    }
)"""

new_fixtures = """from products.models import Product as PlatformProductItem, Category as PlatformCategory
cat_platform, _ = PlatformCategory.objects.get_or_create(name="Audit Category", defaults={"slug": "audit-cat"})
plat_p1, _ = PlatformProductItem.objects.get_or_create(
    sku="AUDIT-BAR-01",
    defaults={
        "name": "Audit Premium Chocolate",
        "barcode": "8901234567890",
        "b2c_price": Decimal("150.00"),
        "mrp": Decimal("150.00"),
        "b2b_price": Decimal("130.00"),
        "category": cat_platform,
        "gst_percent": Decimal("18.00"),
    }
)

p1, _ = Product.objects.get_or_create(
    owner=owner,
    sku="AUDIT-BAR-01",
    defaults={
        "name": "Audit Premium Chocolate",
        "price": Decimal("150.00"),
        "stock": 100,
        "gst_rate": Decimal("18.00"),
    }
)

p2, _ = Product.objects.get_or_create(
    owner=owner,
    sku="AUDIT-BAR-02",
    defaults={
        "name": "Audit Mineral Water 1L",
        "price": Decimal("20.00"),
        "stock": 50,
        "gst_rate": Decimal("0.00"),
    }
)"""

assert old_fixtures in text, "old_fixtures not found"
text = text.replace(old_fixtures, new_fixtures, 1)

# Scenario 1 barcode lookup using SKU (or exact sku/barcode)
target_sc1 = 'req1 = rf.get(f"/commerce/sales/voucher/api/barcode-lookup/?barcode={p1.barcode}")'
replacement_sc1 = 'req1 = rf.get(f"/commerce/sales/voucher/api/barcode-lookup/?barcode={p1.sku}")'
assert target_sc1 in text, "target_sc1 not found"
text = text.replace(target_sc1, replacement_sc1, 1)

# Scenario 5 exact match score check
target_sc5 = """score_exact = _catalog_match_score(p1, p1.barcode)
score_fuzzy = _catalog_match_score(p1, "Audit")
record(5, "Barcode Search Exact Match Scoring Prioritization", score_exact == 100 and score_fuzzy < 100, f"Exact: {score_exact}, Fuzzy: {score_fuzzy}")"""

replacement_sc5 = """score_exact = _catalog_match_score(plat_p1, plat_p1.barcode)
score_fuzzy = _catalog_match_score(plat_p1, "Audit")
record(5, "Barcode Search Exact Match Scoring Prioritization", score_exact == 100 and score_fuzzy < 100, f"Exact: {score_exact}, Fuzzy: {score_fuzzy}")"""
assert target_sc5 in text, "target_sc5 not found"
text = text.replace(target_sc5, replacement_sc5, 1)

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated verify_final_pos_acceptance.py fixtures successfully!")

