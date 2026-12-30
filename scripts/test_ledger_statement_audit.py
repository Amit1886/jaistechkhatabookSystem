import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()
u = User.objects.filter(is_superuser=True).first() or User.objects.first()
c = Client()
c.force_login(u)

# 1. No account specified
r1 = c.get(reverse('reports:erp_ledger_statement'))
print('No account filter status:', r1.status_code)
d1 = r1.json()
print('No account filter payload:', d1.get('status'), '| message:', d1.get('message'), '| accounts avail:', len(d1.get('available_accounts', [])))

# 2. Valid account ID 5
r2 = c.get(reverse('reports:erp_ledger_statement') + '?account_id=5')
print('Account ID 5 status:', r2.status_code)
d2 = r2.json()
print('Account ID 5 payload:', d2.get('status'), '| account:', d2.get('account'), '| entries:', len(d2.get('entries', [])))

# 3. Valid account Code BANK
r3 = c.get(reverse('reports:erp_ledger_statement') + '?account_code=BANK')
print('Account code BANK status:', r3.status_code)
d3 = r3.json()
print('Account code BANK payload:', d3.get('status'), '| account:', d3.get('account'))

# 4. Invalid account ID
r4 = c.get(reverse('reports:erp_ledger_statement') + '?account_id=999999')
print('Account ID 999999 status:', r4.status_code)
d4 = r4.json()
print('Account ID 999999 payload:', d4.get('status'), '| message:', d4.get('message'))
