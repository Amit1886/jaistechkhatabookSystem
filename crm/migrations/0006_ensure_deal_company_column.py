"""
Migration 0006: Ensure crm_deal.company_id exists in the DB.

Migration 0004 used SeparateDatabaseAndState which skipped the actual DDL,
so in-memory/fresh test databases the column is missing.
This migration adds it with IF NOT EXISTS guard via RunSQL.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core_settings', '0009_landingclient_landingmarketingfeature_and_more'),
        ('crm', '0005_crminteraction'),
    ]

    operations = [
        # Idempotent: add company_id to crm_deal if it doesn't already exist.
        # SQLite doesn't support IF NOT EXISTS on ALTER TABLE, so we use a
        # RunSQL with try/except logic via Python-side RunPython.
        migrations.RunPython(
            code=lambda apps, schema_editor: _add_deal_company(apps, schema_editor),
            reverse_code=migrations.RunPython.noop,
        ),
    ]


def _add_deal_company(apps, schema_editor):
    """Add company_id column to crm_deal if it doesn't already exist."""
    db = schema_editor.connection
    table_name = "crm_deal"
    if table_name not in db.introspection.table_names():
        return
    with db.cursor() as cursor:
        col_names = {
            col.name for col in db.introspection.get_table_description(cursor, table_name)
        }
    if "company_id" not in col_names:
        col_type = "bigint" if db.vendor == "postgresql" else "integer"
        quote = db.ops.quote_name
        schema_editor.execute(
            f"ALTER TABLE {quote(table_name)} ADD COLUMN {quote('company_id')} {col_type} "
            f"REFERENCES {quote('core_settings_companysettings')}(id) DEFERRABLE INITIALLY DEFERRED"
        )
