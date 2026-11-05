from django.db import migrations


def ensure_studio_tables(apps, schema_editor):
    """Repair only missing Content Studio tables in databases with drifted history."""
    model_names = (
        "DesignFont",
        "DesignIcon",
        "DesignSticker",
        "DesignTemplate",
        "BrandKit",
        "DesignProject",
        "DesignPage",
        "DesignElement",
        "DesignComment",
        "DesignShareLink",
        "UsageRecord",
        "DesignVersion",
    )
    existing_tables = set(schema_editor.connection.introspection.table_names())
    for model_name in model_names:
        model = apps.get_model("content_studio", model_name)
        if model._meta.db_table not in existing_tables:
            schema_editor.create_model(model)
            existing_tables.add(model._meta.db_table)


class Migration(migrations.Migration):
    dependencies = [
        ("content_studio", "0003_restore_legacy_runtime_columns"),
    ]

    operations = [
        migrations.RunPython(ensure_studio_tables, migrations.RunPython.noop),
    ]

