import os, sys, django
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()
shadab = User.objects.filter(username='Shadab').first()
c = Client()
c.force_login(shadab)

# 1. Test /banking/ redirect
resp = c.get('/banking/')
print(f'/banking/ -> Status: {resp.status_code}, Redirect to: {resp.url}')

# 2. Test rendered dashboard content
resp_dash = c.get('/automation/bank-import/')
print(f'/automation/bank-import/ -> Status: {resp_dash.status_code}')
content = resp_dash.content.decode('utf-8')
checks = [
    'Connected Banking',
    'Multi-Bank Connected Banking Hub',
    'Connect New Bank',
    'Import Statement',
    'Refresh All Accounts',
    'Consolidated Feed',
    'Reconciliation Center',
    'Financial Close',
    'Consolidated Available Balance',
    'Connected Institutions',
    'Bank Sync Center & Logs',
]
for chk in checks:
    present = chk in content
    print(f'   -> "{chk}": {present}')

