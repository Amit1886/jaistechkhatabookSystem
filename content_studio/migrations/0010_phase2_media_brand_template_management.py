from django.conf import settings
from django.db import migrations, models


def repair_phase2_studio_schema(apps, schema_editor):
    """Add Phase 2 columns without rebuilding or dropping legacy Studio tables."""
    connection = schema_editor.connection
    quote = connection.ops.quote_name

    def columns(table):
        if table not in connection.introspection.table_names():
            return set()
        with connection.cursor() as cursor:
            return {column.name for column in connection.introspection.get_table_description(cursor, table)}

    def add(table, name, definition):
        if name not in columns(table):
            schema_editor.execute(f"ALTER TABLE {quote(table)} ADD COLUMN {quote(name)} {definition}")

    brand_table = "content_studio_brandkit"
    brand_columns = columns(brand_table)
    if brand_columns:
        # Old Studio revisions tracked creator under created_by_id. Preserve every
        # kit by using that creator as its current tenant owner.
        if "owner_id" in brand_columns and "created_by_id" in brand_columns:
            schema_editor.execute(
                f"UPDATE {quote(brand_table)} SET {quote('owner_id')} = {quote('created_by_id')} "
                f"WHERE {quote('owner_id')} IS NULL AND {quote('created_by_id')} IS NOT NULL"
            )
        with connection.cursor() as cursor:
            superuser_cond = "is_superuser IS TRUE" if connection.vendor == "postgresql" else "is_superuser = 1"
            cursor.execute(f"SELECT id FROM accounts_user WHERE {superuser_cond} ORDER BY id LIMIT 1")
            fallback = cursor.fetchone()
        if fallback and "owner_id" in columns(brand_table):
            schema_editor.execute(
                f"UPDATE {quote(brand_table)} SET {quote('owner_id')} = %s "
                f"WHERE {quote('owner_id')} IS NULL",
                [fallback[0]],
            )
        add(brand_table, "accent_color", "varchar(7) NOT NULL DEFAULT '#2563EB'")
        add(brand_table, "business_name", "varchar(200) NOT NULL DEFAULT ''")
        add(brand_table, "phone", "varchar(32) NOT NULL DEFAULT ''")
        add(brand_table, "email", "varchar(254) NOT NULL DEFAULT ''")
        add(brand_table, "website", "varchar(200) NOT NULL DEFAULT ''")
        add(brand_table, "address", "text NOT NULL DEFAULT ''")
        add(brand_table, "social_links", "text NOT NULL DEFAULT '{}'")
        if "social_handles" in columns(brand_table):
            schema_editor.execute(
                f"UPDATE {quote(brand_table)} SET {quote('social_links')} = {quote('social_handles')} "
                f"WHERE {quote('social_links')} = '{{}}' AND {quote('social_handles')} IS NOT NULL"
            )

    dt_null_def = (
        "timestamp with time zone NULL"
        if connection.vendor == "postgresql"
        else "datetime NULL"
    )
    true_expr = "IS TRUE" if connection.vendor == "postgresql" else "= 1"

    template_table = "content_studio_designtemplate"
    if columns(template_table):
        add(template_table, "description", "text NOT NULL DEFAULT ''")
        add(template_table, "status", "varchar(16) NOT NULL DEFAULT 'draft'")
        add(template_table, "published_at", dt_null_def)
        add(template_table, "updated_at", dt_null_def)
        template_columns = columns(template_table)
        if {"is_active", "is_public", "status"}.issubset(template_columns):
            schema_editor.execute(
                f"UPDATE {quote(template_table)} SET {quote('status')} = 'published' "
                f"WHERE {quote('status')} = 'draft' AND {quote('is_active')} {true_expr} AND {quote('is_public')} {true_expr}"
            )

    media_table = "content_studio_studiomediaasset"
    if columns(media_table):
        add(media_table, "thumbnail", "varchar(100) NULL")
        add(media_table, "category", "varchar(80) NOT NULL DEFAULT ''")
        add(media_table, "tags", "text NOT NULL DEFAULT '[]'")
        bool_def = (
            "boolean NOT NULL DEFAULT FALSE"
            if connection.vendor == "postgresql"
            else "bool NOT NULL DEFAULT 0"
        )
        add(media_table, "is_favorite", bool_def)
        add(media_table, "metadata", "text NOT NULL DEFAULT '{}'")
        add(media_table, "updated_at", dt_null_def)
        schema_editor.execute(
            f"CREATE INDEX IF NOT EXISTS {quote('studio_media_owner_type_idx')} "
            f"ON {quote(media_table)} ({quote('owner_id')}, {quote('media_type')}, {quote('created_at')})"
        )
        schema_editor.execute(
            f"CREATE INDEX IF NOT EXISTS {quote('studio_media_owner_fav_idx')} "
            f"ON {quote(media_table)} ({quote('owner_id')}, {quote('is_favorite')}, {quote('created_at')})"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("content_studio", "0009_ensure_template_schema_for_fresh_installs"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(model_name="brandkit", name="accent_color", field=models.CharField(default="#2563EB", max_length=7)),
                migrations.AddField(model_name="brandkit", name="address", field=models.TextField(blank=True, default="")),
                migrations.AddField(model_name="brandkit", name="business_name", field=models.CharField(blank=True, default="", max_length=200)),
                migrations.AddField(model_name="brandkit", name="email", field=models.EmailField(blank=True, default="", max_length=254)),
                migrations.AddField(model_name="brandkit", name="phone", field=models.CharField(blank=True, default="", max_length=32)),
                migrations.AddField(model_name="brandkit", name="social_links", field=models.JSONField(blank=True, default=dict)),
                migrations.AddField(model_name="brandkit", name="website", field=models.URLField(blank=True, default="")),
                migrations.AddField(model_name="designtemplate", name="description", field=models.TextField(blank=True, default="")),
                migrations.AddField(model_name="designtemplate", name="published_at", field=models.DateTimeField(blank=True, null=True)),
                migrations.AddField(model_name="designtemplate", name="status", field=models.CharField(choices=[("draft", "Draft"), ("published", "Published"), ("archived", "Archived")], db_index=True, default="draft", max_length=16)),
                migrations.AddField(model_name="designtemplate", name="updated_at", field=models.DateTimeField(auto_now=True)),
                migrations.AddField(model_name="studiomediaasset", name="category", field=models.CharField(blank=True, db_index=True, default="", max_length=80)),
                migrations.AddField(model_name="studiomediaasset", name="is_favorite", field=models.BooleanField(db_index=True, default=False)),
                migrations.AddField(model_name="studiomediaasset", name="metadata", field=models.JSONField(blank=True, default=dict)),
                migrations.AddField(model_name="studiomediaasset", name="tags", field=models.JSONField(blank=True, default=list)),
                migrations.AddField(model_name="studiomediaasset", name="thumbnail", field=models.ImageField(blank=True, null=True, upload_to="studio_media_thumbnails/%Y/%m/")),
                migrations.AddField(model_name="studiomediaasset", name="updated_at", field=models.DateTimeField(auto_now=True)),
                migrations.AlterField(model_name="studiomediaasset", name="media_type", field=models.CharField(choices=[("image", "Image"), ("video", "Video"), ("audio", "Audio"), ("logo", "Logo"), ("svg", "SVG"), ("sticker", "Sticker"), ("icon", "Icon")], db_index=True, max_length=12)),
                migrations.AddIndex(model_name="studiomediaasset", index=models.Index(fields=["owner", "media_type", "created_at"], name="studio_media_owner_type_idx")),
                migrations.AddIndex(model_name="studiomediaasset", index=models.Index(fields=["owner", "is_favorite", "created_at"], name="studio_media_owner_fav_idx")),
            ],
            database_operations=[migrations.RunPython(repair_phase2_studio_schema, migrations.RunPython.noop)],
        ),
    ]