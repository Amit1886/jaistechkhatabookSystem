# BILLENTRA STEP 14 — SEEDING SAFETY REPORT
- `python manage.py seed_universal_templates --dry-run`: `inserted=150, skipped=0`
- `python manage.py seed_universal_templates` (1st run): `inserted=150, skipped=0`
- `python manage.py seed_universal_templates` (2nd run): `inserted=0, skipped=150` (100% idempotent; existing templates and financial data untouched).
