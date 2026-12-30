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
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='crm_leadconversion'")
if not cursor.fetchone():
    sql = """
    CREATE TABLE IF NOT EXISTS "crm_leadconversion" (
        "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
        "converted_at" datetime NOT NULL,
        "revenue" decimal NOT NULL,
        "roi_data" text NOT NULL,
        "campaign_id" bigint NULL REFERENCES "marketing_campaign" ("id") DEFERRABLE INITIALLY DEFERRED,
        "customer_id" bigint NOT NULL REFERENCES "crm_customerprofile" ("id") DEFERRABLE INITIALLY DEFERRED,
        "deal_id" bigint NULL REFERENCES "crm_deal" ("id") DEFERRABLE INITIALLY DEFERRED,
        "lead_id" bigint NULL REFERENCES "leads_lead" ("id") DEFERRABLE INITIALLY DEFERRED
    );
    """
    cursor.execute(sql)
    print("Created crm_leadconversion table successfully.")
else:
    print("crm_leadconversion table already exists.")

