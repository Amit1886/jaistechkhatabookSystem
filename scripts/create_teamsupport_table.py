"""
Create core_settings_teamsupporttenantmapping table.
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

cursor.execute("""
CREATE TABLE IF NOT EXISTS "core_settings_teamsupporttenantmapping" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "approved_at" datetime NOT NULL,
    "note" varchar(500) NOT NULL,
    "approved_by_id" bigint NOT NULL,
    "branch_id" char(32) NULL,
    "created_by_id" bigint NOT NULL,
    "crm_company_id" bigint NOT NULL UNIQUE REFERENCES "core_settings_companysettings" ("id") DEFERRABLE INITIALLY DEFERRED,
    "platform_company_id" char(32) NOT NULL UNIQUE,
    "tenant_id" char(32) NOT NULL
)
""")
cursor.execute('CREATE INDEX IF NOT EXISTS "core_settings_teamsupporttenantmapping_crm_company_id" ON "core_settings_teamsupporttenantmapping" ("crm_company_id")')
connection.commit()
print("Table core_settings_teamsupporttenantmapping created successfully.")

