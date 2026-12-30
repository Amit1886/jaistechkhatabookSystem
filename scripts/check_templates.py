import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.template.loader import get_template

for name in ["core/pc_universal.html", "core/base_ui.html", "base.html", "crm/dashboard.html", "sidebar.html"]:
    try:
        t = get_template(name)
        print(f"{name:<25} -> {t.origin.name}")
    except Exception as e:
        print(f"{name:<25} -> ERROR: {e}")
