import importlib
import unittest
from unittest.mock import MagicMock

from django.db import connection

migration_0005 = importlib.import_module(
    "content_studio.migrations.0005_phase1_gallery_and_media"
)
migration_0006 = importlib.import_module(
    "content_studio.migrations.0006_template_visibility_state"
)
migration_0009 = importlib.import_module(
    "content_studio.migrations.0009_ensure_template_schema_for_fresh_installs"
)
migration_0010 = importlib.import_module(
    "content_studio.migrations.0010_phase2_media_brand_template_management"
)


class RepairPhase1StudioSchemaTests(unittest.TestCase):
    """Verify SQLite and PostgreSQL portability and idempotency of migration 0005."""

    def test_sqlite_idempotent_when_columns_already_exist(self):
        with connection.constraint_checks_disabled():
            with connection.schema_editor() as schema_editor:
                # Should not raise duplicate-column error on existing schema
                migration_0005.repair_phase1_studio_schema(None, schema_editor)

    def test_postgresql_uses_boolean_default_false_when_missing(self):
        mock_cursor = MagicMock()
        mock_connection = MagicMock()
        mock_connection.vendor = "postgresql"
        mock_connection.ops.quote_name = lambda name: f'"{name}"'
        mock_connection.introspection.table_names.return_value = [
            "content_studio_designtemplate",
            "content_studio_studiomediaasset",
            "content_studio_designtemplatefavorite",
        ]
        # Simulate table having id, width, height, orientation (missing is_recommended)
        col_names = ["id", "width", "height", "orientation"]
        mock_connection.introspection.get_table_description.return_value = [
            MagicMock(name=c) for c in col_names
        ]
        for col, desc in zip(
            col_names, mock_connection.introspection.get_table_description.return_value
        ):
            desc.name = col
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        mock_schema_editor = MagicMock()
        mock_schema_editor.connection = mock_connection

        migration_0005.repair_phase1_studio_schema(None, mock_schema_editor)

        executed_sql = [call.args[0] for call in mock_schema_editor.execute.call_args_list]
        self.assertTrue(
            any(
                'ADD COLUMN "is_recommended" boolean NOT NULL DEFAULT FALSE' in sql
                for sql in executed_sql
            ),
            f"Expected PostgreSQL boolean FALSE default in {executed_sql}",
        )

    def test_postgresql_skips_is_recommended_when_already_present(self):
        mock_cursor = MagicMock()
        mock_connection = MagicMock()
        mock_connection.vendor = "postgresql"
        mock_connection.ops.quote_name = lambda name: f'"{name}"'
        mock_connection.introspection.table_names.return_value = [
            "content_studio_designtemplate",
            "content_studio_studiomediaasset",
            "content_studio_designtemplatefavorite",
        ]
        col_names = ["id", "width", "height", "orientation", "is_recommended"]
        mock_connection.introspection.get_table_description.return_value = [
            MagicMock(name=c) for c in col_names
        ]
        for col, desc in zip(
            col_names, mock_connection.introspection.get_table_description.return_value
        ):
            desc.name = col
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        mock_schema_editor = MagicMock()
        mock_schema_editor.connection = mock_connection

        migration_0005.repair_phase1_studio_schema(None, mock_schema_editor)

        executed_sql = [call.args[0] for call in mock_schema_editor.execute.call_args_list]
        self.assertFalse(
            any("is_recommended" in sql for sql in executed_sql),
            f"Did not expect is_recommended DDL when already present: {executed_sql}",
        )



def _make_mock_pg_schema_editor(table_names, existing_cols):
    mock_cursor = MagicMock()
    mock_connection = MagicMock()
    mock_connection.vendor = "postgresql"
    mock_connection.ops.quote_name = lambda name: f'"{name}"'
    mock_connection.introspection.table_names.return_value = table_names
    descs = []
    for c in existing_cols:
        d = MagicMock()
        d.name = c
        descs.append(d)
    mock_connection.introspection.get_table_description.return_value = descs
    mock_connection.cursor.return_value.__enter__.return_value = mock_cursor
    mock_schema_editor = MagicMock()
    mock_schema_editor.connection = mock_connection
    return mock_schema_editor


class RepairMigrations0006To0010Tests(unittest.TestCase):
    """Verify PostgreSQL boolean defaults and idempotency for migrations 0006, 0009, 0010."""

    def test_0006_postgresql_adds_is_public_with_false_default(self):
        se = _make_mock_pg_schema_editor(["content_studio_designtemplate"], ["id"])
        migration_0006.add_visibility_column_if_missing(None, se)
        sqls = [c.args[0] for c in se.execute.call_args_list]
        self.assertTrue(
            any('ADD COLUMN "is_public" boolean NOT NULL DEFAULT FALSE' in s for s in sqls),
            sqls,
        )

    def test_0006_postgresql_skips_when_is_public_exists(self):
        se = _make_mock_pg_schema_editor(
            ["content_studio_designtemplate"], ["id", "is_public"]
        )
        migration_0006.add_visibility_column_if_missing(None, se)
        self.assertEqual(se.execute.call_count, 0)

    def test_0009_postgresql_uses_false_default_for_booleans(self):
        se = _make_mock_pg_schema_editor(["content_studio_designtemplate"], ["id"])
        migration_0009.ensure_template_schema(None, se)
        sqls = [c.args[0] for c in se.execute.call_args_list]
        for col in ("is_public", "is_featured", "is_recommended"):
            self.assertTrue(
                any(f'ADD COLUMN "{col}" boolean NOT NULL DEFAULT FALSE' in s for s in sqls),
                f"Missing PostgreSQL boolean FALSE default for {col}: {sqls}",
            )

    def test_0010_postgresql_uses_false_default_for_is_favorite(self):
        se = _make_mock_pg_schema_editor(
            ["content_studio_studiomediaasset"], ["id"]
        )
        migration_0010.repair_phase2_studio_schema(None, se)
        sqls = [c.args[0] for c in se.execute.call_args_list]
        self.assertTrue(
            any('ADD COLUMN "is_favorite" boolean NOT NULL DEFAULT FALSE' in s for s in sqls),
            sqls,
        )

    def test_sqlite_idempotent_0006_0009_0010(self):
        with connection.constraint_checks_disabled():
            with connection.schema_editor() as schema_editor:
                migration_0006.add_visibility_column_if_missing(None, schema_editor)
                migration_0009.ensure_template_schema(None, schema_editor)
                migration_0010.repair_phase2_studio_schema(None, schema_editor)

    def test_0010_postgresql_boolean_queries_and_no_superuser_fallback(self):
        se = _make_mock_pg_schema_editor(
            ["content_studio_brandkit", "content_studio_designtemplate", "content_studio_studiomediaasset"],
            ["id", "owner_id", "is_active", "is_public", "status"],
        )
        cursor = se.connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = None
        migration_0010.repair_phase2_studio_schema(None, se)

        cursor_sqls = [c.args[0] for c in cursor.execute.call_args_list]
        self.assertTrue(
            any("WHERE is_superuser IS TRUE ORDER BY id LIMIT 1" in s for s in cursor_sqls),
            cursor_sqls,
        )
        exec_sqls = [c.args[0] for c in se.execute.call_args_list]
        self.assertTrue(
            any('"is_active" IS TRUE AND "is_public" IS TRUE' in s for s in exec_sqls),
            exec_sqls,
        )
        self.assertTrue(
            any('"published_at" timestamp with time zone NULL' in s for s in exec_sqls),
            exec_sqls,
        )
        self.assertFalse(
            any('SET "owner_id" = %s' in s for s in exec_sqls),
            "Should not update owner_id when no superuser exists",
        )
