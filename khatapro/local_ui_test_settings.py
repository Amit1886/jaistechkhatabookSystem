from pathlib import Path
from khatapro.test_settings import *  # noqa: F401,F403

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(BASE_DIR / "local_ui_uat.sqlite3"),
    }
}
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
