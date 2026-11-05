from django.db import migrations


def repair_legacy_usage_record_table(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "sqlite":
        return

    table = "content_studio_usagerecord"
    if table not in connection.introspection.table_names():
        return

    with connection.cursor() as cursor:
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
        }
        if "metric" not in columns:
            return

        quote = connection.ops.quote_name
        temporary_table = f"{table}__current_schema"
        user_expression = 'COALESCE("user_id", "owner_id")' if "owner_id" in columns else '"user_id"'
        cursor.execute("PRAGMA foreign_keys = OFF")
        try:
            cursor.execute(
                f"""
                CREATE TABLE {quote(temporary_table)} (
                    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
                    "action" varchar(100) NOT NULL,
                    "metadata" text NOT NULL DEFAULT '{{}}',
                    "created_at" datetime NOT NULL,
                    "project_id" bigint NULL REFERENCES "content_studio_designproject" ("id") DEFERRABLE INITIALLY DEFERRED,
                    "user_id" bigint NOT NULL REFERENCES "accounts_user" ("id") DEFERRABLE INITIALLY DEFERRED
                )
                """
            )
            cursor.execute(
                f"""
                INSERT INTO {quote(temporary_table)}
                    ("id", "action", "metadata", "created_at", "project_id", "user_id")
                SELECT "id", COALESCE("action", 'legacy'), COALESCE("metadata", '{{}}'),
                       "created_at", "project_id", {user_expression}
                FROM {quote(table)}
                WHERE {user_expression} IS NOT NULL
                """
            )
            cursor.execute(f"DROP TABLE {quote(table)}")
            cursor.execute(
                f"ALTER TABLE {quote(temporary_table)} RENAME TO {quote(table)}"
            )
            cursor.execute(
                f"CREATE INDEX {quote('content_studio_usagerecord_project_id_idx')} "
                f"ON {quote(table)} ({quote('project_id')})"
            )
            cursor.execute(
                f"CREATE INDEX {quote('content_studio_usagerecord_user_id_idx')} "
                f"ON {quote(table)} ({quote('user_id')})"
            )
        finally:
            cursor.execute("PRAGMA foreign_keys = ON")


class Migration(migrations.Migration):
    dependencies = [("content_studio", "0007_repair_legacy_designelement_schema")]

    operations = [migrations.RunPython(repair_legacy_usage_record_table, migrations.RunPython.noop)]