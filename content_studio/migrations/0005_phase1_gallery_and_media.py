import json

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def repair_phase1_studio_schema(apps, schema_editor):
    """Upgrade drifted legacy Studio tables without a destructive SQLite rebuild."""
    connection = schema_editor.connection
    quote = connection.ops.quote_name

    def columns(table_name):
        if table_name not in connection.introspection.table_names():
            return set()
        with connection.cursor() as cursor:
            return {
                item.name
                for item in connection.introspection.get_table_description(cursor, table_name)
            }

    def add_column(table_name, column_name, definition):
        if column_name not in columns(table_name):
            schema_editor.execute(
                f"ALTER TABLE {quote(table_name)} ADD COLUMN {quote(column_name)} {definition}"
            )

    template_table = "content_studio_designtemplate"
    template_columns = columns(template_table)
    if template_columns:
        is_recommended_def = (
            "boolean NOT NULL DEFAULT FALSE"
            if connection.vendor == "postgresql"
            else "bool NOT NULL DEFAULT 0"
        )
        for column_name, definition in (
            ("width", "integer NOT NULL DEFAULT 1080"),
            ("height", "integer NOT NULL DEFAULT 1080"),
            ("orientation", "varchar(16) NOT NULL DEFAULT ''"),
            ("is_recommended", is_recommended_def),
        ):
            add_column(template_table, column_name, definition)

        template_columns = columns(template_table)
        if {"id", "title", "config"}.issubset(template_columns):
            has_name = "name" in template_columns
            has_canvas_data = "canvas_data" in template_columns
            fields = ["id", "title", "config", "width", "height", "orientation"]
            if has_name:
                fields.append("name")
            if has_canvas_data:
                fields.append("canvas_data")

            def normalize_scene(raw):
                if not isinstance(raw, dict):
                    return {}
                elements = []
                for index, item in enumerate(raw.get("elements", [])):
                    if not isinstance(item, dict):
                        continue
                    raw_type = str(item.get("type", "text")).lower()
                    element_type = {
                        "rect": "shape",
                        "rectangle": "shape",
                        "circle": "shape",
                    }.get(raw_type, raw_type)
                    if element_type not in {
                        "text", "image", "video", "shape", "line", "frame",
                        "qr", "sticker", "icon", "svg",
                    }:
                        continue
                    style = {}
                    for legacy_key, current_key in {
                        "fill": "fill",
                        "stroke": "stroke",
                        "strokeWidth": "stroke_width",
                        "cornerRadius": "border_radius",
                        "fontSize": "font_size",
                        "fontWeight": "font_weight",
                        "fontFamily": "font_family",
                        "textAlign": "text_align",
                        "color": "color",
                    }.items():
                        if legacy_key in item:
                            style[current_key] = item[legacy_key]
                    if raw_type == "circle":
                        style["shape"] = "circle"
                    elements.append(
                        {
                            "element_type": element_type,
                            "x": item.get("x", 0),
                            "y": item.get("y", 0),
                            "width": item.get("width", 100),
                            "height": item.get("height", 100),
                            "rotation": item.get("rotation", 0),
                            "opacity": item.get("opacity", 1),
                            "content": item.get("text", item.get("content", "")),
                            "style": style,
                            "z_index": item.get("z_index", index),
                        }
                    )
                return {
                    "scene": {
                        "width": raw.get("width", 1080),
                        "height": raw.get("height", 1080),
                        "background_color": raw.get(
                            "background_color", raw.get("background", "#FFFFFF")
                        ),
                        "elements": elements,
                        "pages": raw.get("pages", []),
                    }
                }

            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT {', '.join(quote(field) for field in fields)} "
                    f"FROM {quote(template_table)}"
                )
                field_index = {field: index for index, field in enumerate(fields)}
                for row in cursor.fetchall():
                    legacy_name = (
                        row[field_index["name"]] if has_name else ""
                    )
                    title = (row[field_index["title"]] or "").strip()
                    title = title or (legacy_name or "").strip() or "Untitled design"
                    config_value = row[field_index["config"]]
                    try:
                        config = json.loads(config_value) if config_value else {}
                    except (TypeError, ValueError):
                        config = {}
                    if (
                        (not config or config == {})
                        and has_canvas_data
                        and row[field_index["canvas_data"]]
                    ):
                        try:
                            config = normalize_scene(
                                json.loads(row[field_index["canvas_data"]])
                            )
                        except (TypeError, ValueError):
                            config = {}
                    scene = config.get("scene", config) if isinstance(config, dict) else {}
                    width = int(scene.get("width") or row[field_index["width"]] or 1080)
                    height = int(scene.get("height") or row[field_index["height"]] or 1080)
                    orientation = "square" if width == height else (
                        "landscape" if width > height else "portrait"
                    )
                    cursor.execute(
                        f"UPDATE {quote(template_table)} "
                        f"SET {quote('title')} = %s, {quote('config')} = %s, "
                        f"{quote('width')} = %s, {quote('height')} = %s, "
                        f"{quote('orientation')} = %s WHERE {quote('id')} = %s",
                        [
                            title,
                            json.dumps(config, ensure_ascii=False),
                            width,
                            height,
                            orientation,
                            row[field_index["id"]],
                        ],
                    )

    existing_tables = set(connection.introspection.table_names())
    user_table = "accounts_user"
    if "content_studio_studiomediaasset" not in existing_tables:
        if connection.vendor == "sqlite":
            schema_editor.execute(
                "CREATE TABLE content_studio_studiomediaasset ("
                "id integer NOT NULL PRIMARY KEY AUTOINCREMENT, "
                "name varchar(200) NOT NULL, file varchar(100) NOT NULL, "
                "media_type varchar(12) NOT NULL, content_type varchar(100) NOT NULL DEFAULT '', "
                "file_size bigint NOT NULL DEFAULT 0, created_at datetime NOT NULL, "
                f"owner_id bigint NOT NULL REFERENCES {quote(user_table)} (id) DEFERRABLE INITIALLY DEFERRED)"
            )
        else:
            schema_editor.execute(
                "CREATE TABLE content_studio_studiomediaasset ("
                "id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, "
                "name varchar(200) NOT NULL, file varchar(100) NOT NULL, "
                "media_type varchar(12) NOT NULL, content_type varchar(100) NOT NULL DEFAULT '', "
                "file_size bigint NOT NULL DEFAULT 0, created_at timestamp with time zone NOT NULL, "
                f"owner_id bigint NOT NULL REFERENCES {quote(user_table)} (id) DEFERRABLE INITIALLY DEFERRED)"
            )
        schema_editor.execute(
            "CREATE INDEX content_studio_studiomediaasset_owner_id_idx "
            "ON content_studio_studiomediaasset (owner_id)"
        )

    if "content_studio_designtemplatefavorite" not in existing_tables:
        if connection.vendor == "sqlite":
            schema_editor.execute(
                "CREATE TABLE content_studio_designtemplatefavorite ("
                "id integer NOT NULL PRIMARY KEY AUTOINCREMENT, "
                "created_at datetime NOT NULL, "
                "template_id bigint NOT NULL REFERENCES content_studio_designtemplate (id) DEFERRABLE INITIALLY DEFERRED, "
                f"user_id bigint NOT NULL REFERENCES {quote(user_table)} (id) DEFERRABLE INITIALLY DEFERRED, "
                "CONSTRAINT unique_design_template_favorite UNIQUE (user_id, template_id))"
            )
        else:
            schema_editor.execute(
                "CREATE TABLE content_studio_designtemplatefavorite ("
                "id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, "
                "created_at timestamp with time zone NOT NULL, "
                "template_id bigint NOT NULL REFERENCES content_studio_designtemplate (id) DEFERRABLE INITIALLY DEFERRED, "
                f"user_id bigint NOT NULL REFERENCES {quote(user_table)} (id) DEFERRABLE INITIALLY DEFERRED, "
                "CONSTRAINT unique_design_template_favorite UNIQUE (user_id, template_id))"
            )
        schema_editor.execute(
            "CREATE INDEX content_studio_designtemplatefavorite_template_id_idx "
            "ON content_studio_designtemplatefavorite (template_id)"
        )
        schema_editor.execute(
            "CREATE INDEX content_studio_designtemplatefavorite_user_id_idx "
            "ON content_studio_designtemplatefavorite (user_id)"
        )


class Migration(migrations.Migration):

    dependencies = [
        ("content_studio", "0004_ensure_runtime_schema"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterModelOptions(
                    name="designtemplate",
                    options={"ordering": ["-is_featured", "-usage_count", "-created_at"]},
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="height",
                    field=models.PositiveIntegerField(default=1080),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="industry",
                    field=models.CharField(blank=True, default="", max_length=100),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="is_featured",
                    field=models.BooleanField(default=False),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="is_recommended",
                    field=models.BooleanField(default=False),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="language",
                    field=models.CharField(default="en", max_length=16),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="orientation",
                    field=models.CharField(blank=True, default="", max_length=16),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="owner",
                    field=models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="design_templates",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="subcategory",
                    field=models.CharField(blank=True, default="", max_length=100),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="tags",
                    field=models.JSONField(blank=True, default=list),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="usage_count",
                    field=models.PositiveIntegerField(default=0),
                ),
                migrations.AddField(
                    model_name="designtemplate",
                    name="width",
                    field=models.PositiveIntegerField(default=1080),
                ),
                migrations.AlterField(
                    model_name="designelement",
                    name="element_type",
                    field=models.CharField(
                        choices=[
                            ("text", "Text"), ("image", "Image"), ("video", "Video"),
                            ("shape", "Shape"), ("line", "Line"), ("frame", "Frame"),
                            ("qr", "QR Code"), ("sticker", "Sticker"), ("icon", "Icon"),
                            ("svg", "SVG"),
                        ],
                        max_length=20,
                    ),
                ),
                migrations.CreateModel(
                    name="StudioMediaAsset",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("name", models.CharField(max_length=200)),
                        ("file", models.FileField(upload_to="studio_media/%Y/%m/")),
                        ("media_type", models.CharField(choices=[("image", "Image"), ("video", "Video"), ("svg", "SVG")], max_length=12)),
                        ("content_type", models.CharField(blank=True, default="", max_length=100)),
                        ("file_size", models.PositiveBigIntegerField(default=0)),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="studio_media_assets", to=settings.AUTH_USER_MODEL)),
                    ],
                    options={"ordering": ["-created_at"]},
                ),
                migrations.CreateModel(
                    name="DesignTemplateFavorite",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("template", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="favorites", to="content_studio.designtemplate")),
                        ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="favorite_design_templates", to=settings.AUTH_USER_MODEL)),
                    ],
                    options={
                        "constraints": [
                            models.UniqueConstraint(fields=("user", "template"), name="unique_design_template_favorite"),
                        ],
                    },
                ),
            ],
            database_operations=[
                migrations.RunPython(repair_phase1_studio_schema, migrations.RunPython.noop),
            ],
        ),
    ]
