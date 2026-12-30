import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from django.contrib.auth import get_user_model
from bank_import.brs_service import compute_comprehensive_brs

User = get_user_model()
shadab = User.objects.get(username="Shadab")

brs = compute_comprehensive_brs(shadab, 5)
print(f"status_verdict: {brs['status_verdict']}")
print(f"explanation_note: {brs['explanation_note']}")
