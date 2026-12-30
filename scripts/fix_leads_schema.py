"""
Fix missing columns in leads_lead table.
Checks what columns exist vs what the Django model expects,
then adds any missing columns via ALTER TABLE.
"""
import os, sys

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.db import connection

cursor = connection.cursor()

# 1. Check current leads_lead columns
cursor.execute("PRAGMA table_info(leads_lead)")
rows = cursor.fetchall()
existing_cols = {row[1]: row for row in rows}
print("=== Current leads_lead columns ===")
for col_name, col_info in existing_cols.items():
    print(f"  {col_name}: type={col_info[2]}, notnull={col_info[3]}, default={col_info[4]}")

# 2. Get what Django model expects via sqlmigrate output inspection
# We'll check the leads migrations directly
from leads import models as leads_models
from django.db import models as dm

lead_model = leads_models.Lead
print("\n=== Lead model fields ===")
for field in lead_model._meta.get_fields():
    if hasattr(field, 'column'):
        print(f"  {field.column}: {field.__class__.__name__}")

# 3. Define missing columns to add
missing_to_add = []

# From migration 0003_enterprise_crm_lead_linkage
if 'crm_customer_id' not in existing_cols:
    missing_to_add.append(
        "ALTER TABLE leads_lead ADD COLUMN crm_customer_id bigint NULL REFERENCES crm_customerprofile(id) DEFERRABLE INITIALLY DEFERRED"
    )
    print("\n[MISSING] crm_customer_id - will add")

# Check for other potentially missing columns from later migrations
# From migration 0005 / 0006 (archived, sync)
if 'archived_at' not in existing_cols:
    missing_to_add.append(
        "ALTER TABLE leads_lead ADD COLUMN archived_at datetime NULL"
    )
    print("[MISSING] archived_at - will add")

if 'archived_by_id' not in existing_cols:
    missing_to_add.append(
        "ALTER TABLE leads_lead ADD COLUMN archived_by_id integer NULL REFERENCES accounts_user(id) DEFERRABLE INITIALLY DEFERRED"
    )
    print("[MISSING] archived_by_id - will add")

if 'sync_state' not in existing_cols:
    missing_to_add.append(
        "ALTER TABLE leads_lead ADD COLUMN sync_state varchar(20) NOT NULL DEFAULT 'local'"
    )
    print("[MISSING] sync_state - will add")

if 'last_synced_at' not in existing_cols:
    missing_to_add.append(
        "ALTER TABLE leads_lead ADD COLUMN last_synced_at datetime NULL"
    )
    print("[MISSING] last_synced_at - will add")

# 4. Apply fixes
if missing_to_add:
    print(f"\n=== Applying {len(missing_to_add)} ALTER TABLE statements ===")
    for sql in missing_to_add:
        print(f"  SQL: {sql}")
        try:
            cursor.execute(sql)
            connection.commit()
            print("  -> OK")
        except Exception as e:
            print(f"  -> ERROR: {e}")
else:
    print("\n[OK] No missing columns found in leads_lead.")

# 5. Verify final state
cursor.execute("PRAGMA table_info(leads_lead)")
final_cols = [row[1] for row in cursor.fetchall()]
print("\n=== Final leads_lead columns ===")
print(final_cols)

print("\n=== Done ===")

