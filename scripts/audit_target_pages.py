import os, sys, django
sys.path.insert(0, '.')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
User = get_user_model()
u = User.objects.first()
c = Client()
c.force_login(u)

urls = [
    ('/app/transactions/', 'transaction_list.html'),
    ('/commerce/invoices/', 'invoice_list.html'),
    ('/commerce/payments/', 'payment_list.html'),
    ('/commerce/orders/sales/', 'sales_order_list'),
    ('/commerce/quotations/', 'quotation_list'),
    ('/app/party/list/', 'party_list.html'),
    ('/app/party/list/?type=customer', 'party_customers'),
    ('/app/party/list/?type=supplier', 'party_suppliers'),
    ('/reports/transactions/', 'all_transactions'),
    ('/reports/cash-book/', 'cash_book'),
    ('/reports/sales/', 'sales_report'),
    ('/reports/purchase/', 'purchase_report'),
    ('/reports/stock-summary/', 'stock_summary'),
    ('/reports/gst-report/', 'gst_report'),
    ('/settings/sms/recharge/confirm/', 'sms_confirm'),
]

for url, name in urls:
    resp = c.get(url)
    print(f"{url} ({name}) -> status: {resp.status_code}")
    if resp.status_code == 200:
        html = resp.content.decode('utf-8', errors='ignore')
        btn_count = html.count('<button') + html.count('class="btn')
        bi_count = html.count('bi-')
        has_local_css = 'vendor/bootstrap-icons/bootstrap-icons.css' in html
        has_cdn_css = 'cdn.jsdelivr.net/npm/bootstrap-icons' in html
        print(f"   Length: {len(html)}, Buttons: {btn_count}, bi icons: {bi_count}, Local CSS: {has_local_css}, CDN CSS: {has_cdn_css}")

