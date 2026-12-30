from django.db import migrations


def add_missing_legacy_columns(apps, schema_editor):
    """Repair only columns missing from databases created by pre-Studio releases.

    The original migration used unconditional ALTER TABLE statements.  Current
    fresh installs already get these fields from 0001, whereas a legacy live
    database may not.  Introspection makes the compatibility step safe in both
    cases and does not alter existing data.
    """
    required = {
        "content_studio_brandkit": {
            "owner_id": "bigint NULL REFERENCES accounts_user(id)",
            "font_family": "varchar(100) NOT NULL DEFAULT 'Arial'",
        },
        "content_studio_designproject": {
            "width": "integer NOT NULL DEFAULT 1080",
            "height": "integer NOT NULL DEFAULT 1080",
            "background_color": "varchar(7) NOT NULL DEFAULT '#FFFFFF'",
            "metadata": "text NOT NULL DEFAULT '{}'",
        },
        "content_studio_designtemplate": {
            "title": "varchar(200) NULL",
            "config": "text NOT NULL DEFAULT '{}'",
        },
    }

    connection = schema_editor.connection
    tables = set(connection.introspection.table_names())
    for table, columns in required.items():
        if table not in tables:
            continue
        existing = {
            column.name
            for column in connection.introspection.get_table_description(connection.cursor(), table)
        }
        for name, definition in columns.items():
            if name not in existing:
                schema_editor.execute(
                    f"ALTER TABLE {schema_editor.quote_name(table)} "
                    f"ADD COLUMN {schema_editor.quote_name(name)} {definition}"
                )


class Migration(migrations.Migration):
    """Repair legacy Content Studio tables that predate the recorded schema."""

    dependencies = [("content_studio", "0001_initial")]

    operations = [migrations.RunPython(add_missing_legacy_columns, migrations.RunPython.noop)]
