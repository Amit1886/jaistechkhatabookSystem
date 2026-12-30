"""
Check FK constraint vs actual table situation for Pipeline.
"""
import os, sys
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")
import django; django.setup()
from django.db import connection

cursor = connection.cursor()

# Check what tables exist with "company" in name
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
all_tables = [r[0] for r in cursor.fetchall()]
company_tables = [t for t in all_tables if 'company' in t.lower() or 'setting' in t.lower()]
print("Company/settings tables:", company_tables)

# Check FK metadata on crm_pipeline
cursor.execute("PRAGMA foreign_key_list(crm_pipeline)")
fks = cursor.fetchall()
print("\nFK constraints on crm_pipeline:", fks)

# Check the crm_pipeline CREATE TABLE statement
cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='crm_pipeline'")
row = cursor.fetchone()
print("\ncrm_pipeline CREATE SQL:\n", row[0] if row else "NOT FOUND")

# Now let's see what company ID the test company would get
from core_settings.models import CompanySettings
c, created = CompanySettings.objects.get_or_create(company_name="Debug Test Company")
print(f"\nCompanySettings pk={c.pk}, db_table={CompanySettings._meta.db_table}")

# Check if FK constraint is being enforced
cursor.execute("PRAGMA foreign_keys")
fk_status = cursor.fetchone()
print(f"FK enforcement status: {fk_status}")

# Try inserting directly
try:
    cursor.execute(
        "INSERT INTO crm_pipeline (company_id, name, description, is_active, is_default, created_at, updated_at) VALUES (?, 'Test Pipeline', '', 1, 0, datetime('now'), datetime('now'))",
        [c.pk]
    )
    connection.commit()
    last_id = cursor.lastrowid
    print(f"Direct insert OK, id={last_id}")
    cursor.execute("DELETE FROM crm_pipeline WHERE id=?", [last_id])
    connection.commit()
    print("Cleanup done")
except Exception as e:
    print(f"Direct insert FAILED: {e}")

# Cleanup
CompanySettings.objects.filter(company_name="Debug Test Company").delete()

