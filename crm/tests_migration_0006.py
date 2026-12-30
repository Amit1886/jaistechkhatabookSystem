import importlib
import unittest
from unittest.mock import MagicMock

from django.db import connection

migration_0006 = importlib.import_module("crm.migrations.0006_ensure_deal_company_column")


def _make_mock_pg_schema_editor(existing_cols):
    mock_cursor = MagicMock()
    mock_connection = MagicMock()
    mock_connection.vendor = "postgresql"
    mock_connection.ops.quote_name = lambda name: f'"{name}"'
    mock_connection.introspection.table_names.return_value = ["crm_deal"]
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


class CrmMigration0006Tests(unittest.TestCase):
    """Verify backend-neutral introspection and idempotency for crm.0006."""

    def test_sqlite_idempotent_when_company_id_exists(self):
        with connection.constraint_checks_disabled():
            with connection.schema_editor() as schema_editor:
                migration_0006._add_deal_company(None, schema_editor)

    def test_postgresql_skips_when_company_id_exists(self):
        se = _make_mock_pg_schema_editor(["id", "company_id"])
        migration_0006._add_deal_company(None, se)
        self.assertEqual(se.execute.call_count, 0)

    def test_postgresql_adds_company_id_when_missing(self):
        se = _make_mock_pg_schema_editor(["id"])
        migration_0006._add_deal_company(None, se)
        sqls = [c.args[0] for c in se.execute.call_args_list]
        self.assertTrue(
            any('ADD COLUMN "company_id" bigint REFERENCES "core_settings_companysettings"(id)' in s for s in sqls),
            sqls,
        )

    def test_postgresql_idempotent_second_execution(self):
        se = _make_mock_pg_schema_editor(["id", "company_id"])
        migration_0006._add_deal_company(None, se)
        migration_0006._add_deal_company(None, se)
        self.assertEqual(se.execute.call_count, 0)
