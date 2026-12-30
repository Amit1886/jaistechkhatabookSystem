import os, sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test.client import Client
from django.contrib.auth import get_user_model
User = get_user_model()
shadab = User.objects.filter(username='Shadab').first()
c = Client()
c.force_login(shadab)

paths = [
    '/ledger/financial-close/',
    '/ledger/financial-close/periods/new/',
    '/ledger/financial-close/periods/1/',
    '/automation/bank-import/reconcile/',
    '/automation/bank-import/gateway-reconciliation/',
    '/automation/bank-import/proposed-adjustments/',
    '/automation/bank-import/opening-balances/',
    '/automation/bank-import/brs/',
]

for p in paths:
    r = c.get(p)
    print(f'{p} -> HTTP {r.status_code}, len={len(r.content)}')

