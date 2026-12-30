"""
Migration 0006: Ensure leads_lead.campaign_id and leads_lead.crm_customer_id exist.

leads.0003_enterprise_crm_lead_linkage used SeparateDatabaseAndState with
database_operations=[], so on fresh databases both physical columns, their
FK constraints, and indexes are missing. This forward-only, idempotent
migration repairs any missing columns, FK constraints, and indexes without
altering Django migration state.
"""

from django.db import migrations


def _ensure_lead_linkage_columns(apps, schema_editor):
    db = schema_editor.connection
    table_name = "leads_lead"
    existing_tables = set(db.introspection.table_names())
    if table_name not in existing_tables:
        return

    with db.cursor() as cursor:
        existing_cols = {
            col.name for col in db.introspection.get_table_description(cursor, table_name)
        }
        constraints = db.introspection.get_constraints(cursor, table_name)

    existing_fk_cols = {
        tuple(c["columns"])[0]
        for c in constraints.values()
        if c.get("foreign_key") and len(c.get("columns", [])) == 1
    }
    existing_idx_cols = {
        tuple(c["columns"])[0]
        for c in constraints.values()
        if c.get("index") and len(c.get("columns", [])) == 1
    }

    quote = db.ops.quote_name
    col_type = "bigint" if db.vendor == "postgresql" else "integer"

    specs = [
        ("campaign_id", "marketing_campaign", "leads_lead_campaign_id_fk", "leads_lead_campaign_id_idx"),
        ("crm_customer_id", "crm_customerprofile", "leads_lead_crm_customer_id_fk", "leads_lead_crm_customer_id_idx"),
    ]

    for col_name, target_table, fk_name, idx_name in specs:
        if target_table not in existing_tables:
            continue

        if col_name not in existing_cols:
            schema_editor.execute(
                f"ALTER TABLE {quote(table_name)} ADD COLUMN {quote(col_name)} {col_type} NULL"
            )

        if col_name not in existing_fk_cols:
            if db.vendor == "postgresql":
                schema_editor.execute(
                    f"ALTER TABLE {quote(table_name)} "
                    f"ADD CONSTRAINT {quote(fk_name)} FOREIGN KEY ({quote(col_name)}) "
                    f"REFERENCES {quote(target_table)}({quote('id')}) DEFERRABLE INITIALLY DEFERRED"
                )

        if col_name not in existing_idx_cols:
            schema_editor.execute(
                f"CREATE INDEX IF NOT EXISTS {quote(idx_name)} ON {quote(table_name)} ({quote(col_name)})"
            )


class Migration(migrations.Migration):

    dependencies = [
        ("leads", "0006_phase1_archive_and_sync_state"),
        ("marketing", "0004_creativeasset_caption_creativeasset_file_and_more"),
        ("crm", "0004_enterprise_crm_lead_linkage"),
    ]

    operations = [
        migrations.RunPython(
            code=_ensure_lead_linkage_columns,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
