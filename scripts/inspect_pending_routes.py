import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

u = get_user_model().objects.filter(is_staff=True).first()
c = Client()
c.force_login(u)

r1 = c.get('/commerce/sales/voucher/entry/')
print("r1 /commerce/sales/voucher/entry/:", r1.status_code, [t.name for t in r1.templates if t.name])

r2 = c.get('/commerce/sales/voucher/create/')
print("r2 /commerce/sales/voucher/create/:", r2.status_code, [t.name for t in r2.templates if t.name])

r_cust = c.get('/portal/customer/dashboard/')
print("r_cust /portal/customer/dashboard/:", r_cust.status_code, [t.name for t in r_cust.templates if t.name])

