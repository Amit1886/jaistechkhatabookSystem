import os
from khatapro.local_ui_test_settings import *  # noqa: F401, F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("PG_UAT_DB", "billentra_uat"),
        "USER": os.environ.get("PG_UAT_USER", "billentra_uat"),
        "PASSWORD": os.environ.get("PG_UAT_PASSWORD", "billentra_uat_pass"),
        "HOST": "127.0.0.1",
        "PORT": "5432",
    }
}
