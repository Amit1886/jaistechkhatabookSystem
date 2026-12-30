import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.db import connection

cursor = connection.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='crm_crminteraction'")
if not cursor.fetchone():
    sql = """
    CREATE TABLE IF NOT EXISTS "crm_crminteraction" (
        "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
        "channel" varchar(20) NOT NULL,
        "subject" varchar(200) NOT NULL,
        "body" text NOT NULL,
        "scheduled_at" datetime NULL,
        "completed_at" datetime NULL,
        "status" varchar(20) NOT NULL,
        "metadata" text NOT NULL,
        "created_at" datetime NOT NULL,
        "customer_id" bigint NOT NULL REFERENCES "crm_customerprofile" ("id") DEFERRABLE INITIALLY DEFERRED,
        "lead_id" bigint NULL REFERENCES "leads_lead" ("id") DEFERRABLE INITIALLY DEFERRED,
        "owner_id" bigint NULL REFERENCES "accounts_user" ("id") DEFERRABLE INITIALLY DEFERRED
    );
    """
    cursor.execute(sql)
    print("Created crm_crminteraction table successfully.")
else:
    print("crm_crminteraction table already exists.")

