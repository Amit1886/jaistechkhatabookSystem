"""
Recreate crm_pipeline, crm_pipelinestage, and crm_deal tables with correct Django schema.
Existing row count is verified to be 0 first.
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

# Verify row counts
for tbl in ['crm_deal', 'crm_pipelinestage', 'crm_pipeline']:
    cursor.execute(f"SELECT count(*) FROM {tbl}")
    count = cursor.fetchone()[0]
    print(f"{tbl} count: {count}")
    if count > 0:
        print(f"ABORT: {tbl} has data! Cannot safely recreate.")
        sys.exit(1)

# Drop old empty tables
print("Dropping old empty tables in reverse dependency order...")
cursor.execute("PRAGMA foreign_keys = OFF")
cursor.execute("DROP TABLE IF EXISTS crm_deal")
cursor.execute("DROP TABLE IF EXISTS crm_pipelinestage")
cursor.execute("DROP TABLE IF EXISTS crm_pipeline")

# Create tables matching Django models
print("Creating crm_pipeline...")
cursor.execute("""
CREATE TABLE "crm_pipeline" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "name" varchar(180) NOT NULL,
    "description" text NOT NULL,
    "is_default" bool NOT NULL DEFAULT 0,
    "is_active" bool NOT NULL DEFAULT 1,
    "created_at" datetime NOT NULL,
    "updated_at" datetime NOT NULL,
    "company_id" bigint NULL REFERENCES "core_settings_companysettings" ("id") DEFERRABLE INITIALLY DEFERRED
)
""")

print("Creating crm_pipelinestage...")
cursor.execute("""
CREATE TABLE "crm_pipelinestage" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "name" varchar(120) NOT NULL,
    "color" varchar(7) NOT NULL DEFAULT '#8b5cf6',
    "probability" integer unsigned NOT NULL DEFAULT 0 CHECK ("probability" >= 0),
    "sort_order" integer unsigned NOT NULL DEFAULT 0 CHECK ("sort_order" >= 0),
    "is_active" bool NOT NULL DEFAULT 1,
    "created_at" datetime NOT NULL,
    "pipeline_id" bigint NOT NULL REFERENCES "crm_pipeline" ("id") DEFERRABLE INITIALLY DEFERRED
)
""")

print("Creating crm_deal...")
cursor.execute("""
CREATE TABLE "crm_deal" (
    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
    "title" varchar(220) NOT NULL,
    "description" text NOT NULL DEFAULT '',
    "value" decimal NOT NULL DEFAULT 0,
    "currency" varchar(10) NOT NULL DEFAULT 'INR',
    "expected_close_date" date NULL,
    "is_won" bool NOT NULL DEFAULT 0,
    "is_lost" bool NOT NULL DEFAULT 0,
    "lost_reason" varchar(200) NOT NULL DEFAULT '',
    "metadata" text NOT NULL DEFAULT '{}' CHECK ((JSON_VALID("metadata") OR "metadata" IS NULL)),
    "created_at" datetime NOT NULL,
    "updated_at" datetime NOT NULL,
    "company_id" bigint NULL REFERENCES "core_settings_companysettings" ("id") DEFERRABLE INITIALLY DEFERRED,
    "customer_id" bigint NOT NULL REFERENCES "crm_customerprofile" ("id") DEFERRABLE INITIALLY DEFERRED,
    "pipeline_id" bigint NOT NULL REFERENCES "crm_pipeline" ("id") DEFERRABLE INITIALLY DEFERRED,
    "stage_id" bigint NOT NULL REFERENCES "crm_pipelinestage" ("id") DEFERRABLE INITIALLY DEFERRED
)
""")

# Recreate indices
cursor.execute('CREATE INDEX IF NOT EXISTS "crm_pipeline_company_id_idx" ON "crm_pipeline" ("company_id")')
cursor.execute('CREATE INDEX IF NOT EXISTS "crm_pipelinestage_pipeline_id_idx" ON "crm_pipelinestage" ("pipeline_id")')
cursor.execute('CREATE INDEX IF NOT EXISTS "crm_deal_company_id_idx" ON "crm_deal" ("company_id")')
cursor.execute('CREATE INDEX IF NOT EXISTS "crm_deal_customer_id_idx" ON "crm_deal" ("customer_id")')
cursor.execute('CREATE INDEX IF NOT EXISTS "crm_deal_pipeline_id_idx" ON "crm_deal" ("pipeline_id")')
cursor.execute('CREATE INDEX IF NOT EXISTS "crm_deal_stage_id_idx" ON "crm_deal" ("stage_id")')

cursor.execute("PRAGMA foreign_keys = ON")
connection.commit()

print("Schema recreation completed successfully!")

