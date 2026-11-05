from django.db import migrations


def add_missing_runtime_columns(apps, schema_editor):
    """Add only columns required by the current Studio source to legacy tables.

    Earlier Studio migrations were applied to the live database but are no longer
    present in this checkout.  The database contains the richer legacy schema;
    this migration is deliberately additive so no existing Studio data is
    deleted or rewritten.
    """

    required = {
        "content_studio_designelement": {
            "style": "TEXT NOT NULL DEFAULT '{}'",
        },
        "content_studio_designcomment": {
            "content": "TEXT NOT NULL DEFAULT ''",
        },
        "content_studio_designfont": {
            "name": "varchar(100) NOT NULL DEFAULT ''",
            "file": "varchar(100) NOT NULL DEFAULT ''",
            "is_premium": "bool NOT NULL DEFAULT 0",
            "created_at": "datetime NULL",
        },
        "content_studio_designicon": {
            "svg_content": "TEXT NOT NULL DEFAULT ''",
            "is_premium": "bool NOT NULL DEFAULT 0",
        },
        "content_studio_designsticker": {
            "image": "varchar(100) NOT NULL DEFAULT ''",
            "is_premium": "bool NOT NULL DEFAULT 0",
            "created_at": "datetime NULL",
        },
        "content_studio_designversion": {
            "snapshot": "TEXT NOT NULL DEFAULT '{}'",
            "note": "TEXT NOT NULL DEFAULT ''",
        },
        "content_studio_designsharelink": {
            "can_edit": "bool NOT NULL DEFAULT 0",
        },
        "content_studio_usagerecord": {
            "action": "varchar(100) NOT NULL DEFAULT 'legacy'",
            "project_id": "bigint NULL",
            "user_id": "bigint NULL",
        },
    }

    connection = schema_editor.connection
    tables = set(connection.introspection.table_names())
    for table, columns in required.items():
        if table not in tables:
            continue
        existing = {
            column.name
            for column in connection.introspection.get_table_description(
                connection.cursor(), table
            )
        }
        for name, definition in columns.items():
            if name not in existing:
                schema_editor.execute(
                    f"ALTER TABLE {schema_editor.quote_name(table)} "
                    f"ADD COLUMN {schema_editor.quote_name(name)} {definition}"
                )


class Migration(migrations.Migration):
    dependencies = [("content_studio", "0002_repair_legacy_schema")]

    operations = [migrations.RunPython(add_missing_runtime_columns, migrations.RunPython.noop)]
