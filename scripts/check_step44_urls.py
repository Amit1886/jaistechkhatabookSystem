import os, sys
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
User = get_user_model()
u = User.objects.filter(is_superuser=True).first() or User.objects.first()
c = Client()
c.force_login(u)

urls = [
    '/app/transactions/',
    '/commerce/invoices/',
    '/commerce/payments/',
    '/commerce/orders/sales/',
    '/commerce/quotations/',
    '/app/party/list/',
    '/app/party/list/?type=customer',
    '/app/party/list/?type=supplier',
    '/reports/transactions/',
    '/reports/cash-book/',
    '/reports/sales/',
    '/reports/purchase/',
    '/reports/stock-summary/',
    '/reports/gst-report/',
    '/settings/sms/recharge/confirm/'
]

for url in urls:
    res = c.get(url, follow=False)
    has_bi = b'class="bi ' in res.content or b"class='bi " in res.content or b'bi-' in res.content
    print(f'{url:35} -> HTTP {res.status_code} | bytes: {len(res.content)} | has_bi: {has_bi}')
    if res.status_code in (301, 302):
        print(f'   -> Redirects to: {res.headers.get("Location")}')
