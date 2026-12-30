from django.db import migrations, models


def add_visibility_column_if_missing(apps, schema_editor):
    """Keep both the legacy runtime database and fresh installs in sync."""
    connection = schema_editor.connection
    table = "content_studio_designtemplate"
    if table not in connection.introspection.table_names():
        return
    with connection.cursor() as cursor:
        columns = {
            item.name
            for item in connection.introspection.get_table_description(cursor, table)
        }
    if "is_public" not in columns:
        quote = connection.ops.quote_name
        bool_def = (
            "boolean NOT NULL DEFAULT FALSE"
            if connection.vendor == "postgresql"
            else "bool NOT NULL DEFAULT 0"
        )
        schema_editor.execute(
            f"ALTER TABLE {quote(table)} ADD COLUMN {quote('is_public')} "
            f"{bool_def}"
        )


class Migration(migrations.Migration):
    dependencies = [("content_studio", "0005_phase1_gallery_and_media")]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name="designtemplate",
                    name="is_public",
                    field=models.BooleanField(default=False),
                ),
            ],
            database_operations=[
                migrations.RunPython(add_visibility_column_if_missing, migrations.RunPython.noop),
            ],
        ),
    ]
