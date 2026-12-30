import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from core_settings.models import CompanySettings
import inspect
fields = [(f.name, f.get_internal_type()) for f in CompanySettings._meta.get_fields() if hasattr(f, 'get_internal_type')]
for name, ftype in fields:
    print(f"  {name:<30} {ftype}")

