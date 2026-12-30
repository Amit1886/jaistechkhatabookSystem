import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.urls import resolve, reverse
try:
    print('billing:choose_plan ->', reverse('billing:choose_plan'))
except Exception as e:
    print('reverse choose_plan err:', e)

try:
    match = resolve('/billing/choose-plan/')
    print('resolve /billing/choose-plan/ ->', match.func, match.view_name)
except Exception as e:
    print('resolve /billing/choose-plan/ err:', e)

try:
    match = resolve('/billing/users/110/edit/')
    print('resolve /billing/users/110/edit/ ->', match.func, match.view_name)
except Exception as e:
    print('resolve /billing/users/110/edit/ err:', e)

try:
    match = resolve('/commerce/sales/voucher/9/')
    print('resolve /commerce/sales/voucher/9/ ->', match.func, match.view_name)
except Exception as e:
    print('resolve /commerce/sales/voucher/9/ err:', e)

from django.contrib.auth import get_user_model
User = get_user_model()
u110 = User.objects.filter(id=110).first()
print('User 110:', u110)
if not u110:
    print('User count:', User.objects.count())
    print('Max user ID:', User.objects.order_by('-id').first().id if User.objects.exists() else None)

import inspect
from commerce import views as commerce_views
from commerce.models import SalesVoucher, Order, Invoice
v9 = SalesVoucher.objects.select_related('party', 'order').filter(invoice_no=9).first()
print('\nv9:', v9)
if v9:
    print('party:', v9.party, 'party.id:', getattr(v9.party, 'id', None))
    print('order:', v9.order, 'order.id:', getattr(v9.order, 'id', None))
    if v9.order:
        print('order.invoice:', getattr(v9.order, 'invoice', None), 'invoice.id:', getattr(getattr(v9.order, 'invoice', None), 'id', None))
    print('items count:', v9.items.count())
    for it in v9.items.all():
        print(' item:', it.product, 'prod_id:', getattr(it.product, 'id', None), 'wh:', it.warehouse)



from billing import views as billing_views

print('\n=== COMMERCE: sales_voucher_detail ===')
lines, _ = inspect.getsourcelines(commerce_views.sales_voucher_detail)
print(''.join(lines[:45]))

print('\n=== BILLING: choose_plan ===')
lines, _ = inspect.getsourcelines(billing_views.choose_plan)
print(''.join(lines[:45]))

print('\n=== BILLING: users_edit ===')
lines, _ = inspect.getsourcelines(billing_views.users_edit)
print(''.join(lines[:45]))

routes = [
    ('party_view', 'khataapp:party_view', {'party_id': 4}),
    ('invoice_view', 'commerce:invoice_view', {'invoice_id': 144}),
    ('order_detail', 'commerce:order_detail', {'pk': 149}),
    ('product_detail', 'commerce:product_detail', {'id': 30}),
    ('sales_order_list', 'commerce:sales_order_list', {}),
    ('voucher_list', 'commerce:voucher_list', {}),
    ('sales_voucher_detail', 'commerce:sales_voucher_detail', {'invoice_no': 9}),
]
from billing import views
for fn_name in ['upgrade_plan', 'plan_management', 'start_upgrade']:
    fn = getattr(views, fn_name, None)
    print(f'\n=== {fn_name} ===')
    if fn:
        lines, start = inspect.getsourcelines(fn)
        print(f'Defined at line {start}:')
        print(''.join(lines[:25]))
    else:
        print('Not found')

if v9 and v9.party and v9.party.owner:
    print('Owner of v9:', v9.party.owner.username, 'ID:', v9.party.owner.id)
    print('is_staff:', v9.party.owner.is_staff, 'is_superuser:', v9.party.owner.is_superuser)
    print('is_active:', v9.party.owner.is_active)

for name, r, kwargs in routes:
    try:
        url = reverse(r, kwargs=kwargs)
        print(f'{name} ({r}) -> {url}')
    except Exception as e:
        print(f'{name} ({r}) err: {e}')


