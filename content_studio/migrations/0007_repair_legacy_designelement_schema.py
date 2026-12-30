from django.db import migrations


def repair_legacy_design_element_table(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "sqlite":
        return

    table = "content_studio_designelement"
    if table not in connection.introspection.table_names():
        return

    with connection.cursor() as cursor:
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
        }
        if "shape_type" not in columns:
            return

        quote = connection.ops.quote_name
        temporary_table = f"{table}__current_schema"
        cursor.execute("PRAGMA foreign_keys = OFF")
        try:
            cursor.execute(
                f"""
                CREATE TABLE {quote(temporary_table)} (
                    "id" integer NOT NULL PRIMARY KEY AUTOINCREMENT,
                    "element_type" varchar(20) NOT NULL,
                    "x" real NOT NULL,
                    "y" real NOT NULL,
                    "width" real NOT NULL,
                    "height" real NOT NULL,
                    "rotation" real NOT NULL,
                    "opacity" real NOT NULL,
                    "content" text NOT NULL,
                    "style" text NOT NULL DEFAULT '{{}}',
                    "z_index" integer NOT NULL,
                    "created_at" datetime NOT NULL,
                    "project_id" bigint NOT NULL REFERENCES "content_studio_designproject" ("id") DEFERRABLE INITIALLY DEFERRED
                )
                """
            )
            cursor.execute(
                f"""
                INSERT INTO {quote(temporary_table)}
                    ("id", "element_type", "x", "y", "width", "height",
                     "rotation", "opacity", "content", "style", "z_index",
                     "created_at", "project_id")
                SELECT "id", "element_type", "x", "y", "width", "height",
                       "rotation", COALESCE("opacity", 1), COALESCE("content", ''),
                       COALESCE("style", '{{}}'), COALESCE("z_index", 0),
                       "created_at", "project_id"
                FROM {quote(table)}
                """
            )
            cursor.execute(f"DROP TABLE {quote(table)}")
            cursor.execute(
                f"ALTER TABLE {quote(temporary_table)} RENAME TO {quote(table)}"
            )
            cursor.execute(
                f"CREATE INDEX {quote('content_studio_designelement_project_id_idx')} "
                f"ON {quote(table)} ({quote('project_id')})"
            )
        finally:
            cursor.execute("PRAGMA foreign_keys = ON")


class Migration(migrations.Migration):
    dependencies = [("content_studio", "0006_template_visibility_state")]

    operations = [migrations.RunPython(repair_legacy_design_element_table, migrations.RunPython.noop)]