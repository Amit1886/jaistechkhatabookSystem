"""Test settings that use file-based SQLite for --keepdb support."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("BILLENTRA_SKIP_DOTENV", "1")
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-isolated-secret-key-not-for-prod")
os.environ.setdefault("DEBUG", "1")

from khatapro.settings import *

INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "daphne"]

# This marker is intentionally independent of DEBUG and is consumed by the
# central test-only guard before tests load provider clients or tasks.
TEST_SAFETY_MODE = True
TEST_NETWORK_DISABLED = True
DISABLE_CELERY = True
CELERY_TASK_ALWAYS_EAGER = False
CELERY_BROKER_URL = "memory://"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

_test_root = (Path(tempfile.gettempdir()) / "billentra-isolated-tests").resolve()
_test_root.mkdir(parents=True, exist_ok=True)
# The configured SQLite database and Django's created test database must not
# be the same file.  Sharing them caused partially-applied migrations to be
# reused by the test runner.
_run_id = os.environ.get("BILLENTRA_TEST_RUN_ID") or str(os.getpid())
_base_db_name = _test_root / f"base-{_run_id}.sqlite3"
_test_db_name = _test_root / f"django-test-{_run_id}.sqlite3"
_test_db_path = _test_db_name.resolve()
_server_db_override = os.environ.get("BILLENTRA_TEST_SERVER_DB", "").strip()
if _server_db_override:
    _server_db_path = Path(_server_db_override).resolve()
    # A browser-UAT server may reuse an already-created disposable test DB, but
    # it must never point outside the dedicated temporary test root.
    if _server_db_path.parent != _test_root or _server_db_path.suffix.lower() != ".sqlite3":
        sys.stderr.write("[FATAL] BILLENTRA_TEST_SERVER_DB must be a SQLite file in billentra-isolated-tests.\n")
        sys.exit(1)
    _base_db_name = _server_db_path

# --- Fail-closed guard: never let tests touch the live database ---
# settings.py was imported above; DATABASES may still point at the production
# DB. Capture the resolved production path and compare it to the test DB path.
# If they match, tests would modify production data — abort before any harm.
_prod_db_name = DATABASES.get("default", {}).get("NAME", "")
_prod_db_path = Path(_prod_db_name).resolve() if _prod_db_name else None

if _prod_db_path is not None and _test_db_path == _prod_db_path:
    sys.stderr.write(
        "\n[FATAL] Test database resolves to the LIVE database path.\n"
        f"  live DB:      {_prod_db_path}\n"
        f"  test DB:      {_test_db_path}\n"
        "Aborting to prevent test-induced modifications to production data.\n"
    )
    sys.exit(1)

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(_base_db_name),
        "TEST": {
            "NAME": str(_test_db_name),
            "SERIALIZE": False,
        },
    }
}

# Reject unsafe credentials and install the global network block only in these
# isolated settings.  The guard raises rather than returning fake success.
os.environ["BILLENTRA_TEST_SAFETY_MODE"] = "1"
from khatapro.test_safety import install_network_guard, validate_test_safety_configuration
validate_test_safety_configuration()
install_network_guard()

