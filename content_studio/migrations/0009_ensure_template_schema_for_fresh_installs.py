from django.db import migrations


def ensure_template_schema(apps, schema_editor):
    """Keep legacy desktop databases and fresh installs on the same Studio schema."""
    connection = schema_editor.connection
    table = "content_studio_designtemplate"
    if table not in connection.introspection.table_names():
        return

    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
        }

    definitions = {
        "owner_id": 'bigint NULL REFERENCES "accounts_user" ("id") DEFERRABLE INITIALLY DEFERRED',
        "subcategory": "varchar(100) NOT NULL DEFAULT ''",
        "tags": "text NOT NULL DEFAULT '[]'",
        "industry": "varchar(100) NOT NULL DEFAULT ''",
        "language": "varchar(16) NOT NULL DEFAULT 'en'",
        "orientation": "varchar(16) NOT NULL DEFAULT ''",
        "width": "integer NOT NULL DEFAULT 1080",
        "height": "integer NOT NULL DEFAULT 1080",
        "is_public": (
            "boolean NOT NULL DEFAULT FALSE"
            if connection.vendor == "postgresql"
            else "bool NOT NULL DEFAULT 0"
        ),
        "is_featured": (
            "boolean NOT NULL DEFAULT FALSE"
            if connection.vendor == "postgresql"
            else "bool NOT NULL DEFAULT 0"
        ),
        "is_recommended": (
            "boolean NOT NULL DEFAULT FALSE"
            if connection.vendor == "postgresql"
            else "bool NOT NULL DEFAULT 0"
        ),
        "usage_count": "integer NOT NULL DEFAULT 0",
    }
    for name, definition in definitions.items():
        if name not in columns:
            schema_editor.execute(
                f"ALTER TABLE {quote(table)} ADD COLUMN {quote(name)} {definition}"
            )

    # The state migration already declares these fields. This migration only repairs
    # physical schemas that did not have legacy columns at the time 0005 ran.
    with connection.cursor() as cursor:
        cursor.execute(
            f"CREATE INDEX IF NOT EXISTS {quote('content_studio_designtemplate_owner_id_idx')} "
            f"ON {quote(table)} ({quote('owner_id')})"
        )


class Migration(migrations.Migration):
    dependencies = [("content_studio", "0008_repair_legacy_usagerecord_schema")]

    operations = [migrations.RunPython(ensure_template_schema, migrations.RunPython.noop)]