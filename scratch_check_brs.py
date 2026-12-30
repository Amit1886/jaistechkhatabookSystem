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

for ba_id in [1, 5]:
    brs = compute_comprehensive_brs(shadab, ba_id)
    print(f"BRS for Account #{ba_id}:")
    for k, v in brs.items():
        if k != "reconciled_transactions" and k != "unreconciled_items":
            print(f"  {k}: {v}")
    print("-" * 40)
