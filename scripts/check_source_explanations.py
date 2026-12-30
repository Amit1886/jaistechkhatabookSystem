import os
import sys
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from core.services.clickable_service import transaction_source_explanation_api

User = get_user_model()
u = User.objects.filter(is_superuser=True).first() or User.objects.first()
rf = RequestFactory()

test_cases = [
    ('bank_transaction', 1),
    ('bank_transaction', 729),
    ('ledger_transaction', 405),
    ('ledger_transaction', 406),
]

for ref_type, ref_id in test_cases:
    req = rf.get(f'/api/transactions/{ref_type}/{ref_id}/source-explanation/')
    req.user = u
    res = transaction_source_explanation_api(req, ref_type, ref_id)
    if res.status_code == 200:
        d = json.loads(res.content.decode('utf-8'))
        print(f'{ref_type} #{ref_id}: state="{d.get("provenance_state")}", title="{d.get("title")}"')
    else:
        print(f'{ref_type} #{ref_id}: HTTP {res.status_code}')
