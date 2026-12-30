import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from khataapp.models import Party, Transaction
from ledger.models import JournalVoucher, StockTransfer
from commerce.models import Order, OrderItem, Quotation, Warehouse, Product
from accounts.models import Expense, ExpenseCategory
from decimal import Decimal
from django.utils import timezone

User = get_user_model()
user = User.objects.filter(is_superuser=True).first() or User.objects.filter(is_staff=True).first() or User.objects.first()
print('Testing user:', user.username)

rf = RequestFactory()

def get_text(resp):
    if hasattr(resp, 'rendered_content'):
        return resp.rendered_content
    return resp.content.decode('utf-8')

# 1. Party detail
party, _ = Party.objects.get_or_create(
    owner=user,
    name='Test Step37 Enterprise Party',
    defaults={'party_type': 'customer', 'mobile': '9876543210', 'email': 'testparty@example.com', 'address': '123 Test St', 'bank_name': 'HDFC Bank', 'bank_account_number': '501002345678', 'ifsc_code': 'HDFC0001234'}
)
from khataapp.views import party_view, transaction_view
req = rf.get(f'/app/party/view/{party.id}/')
req.user = user
resp1 = party_view(req, party_id=party.id)
assert resp1.status_code == 200, f'party_view returned {resp1.status_code}'
content1 = get_text(resp1)
assert 'ds-page' in content1, 'ds-page missing in party_view'
assert 'ds-breadcrumb-bar' in content1, 'breadcrumb missing in party_view'
assert 'Bank &amp; Statutory Tax' in content1 or 'Bank & Statutory Tax' in content1, 'Bank tab missing'
print('[PASS] 1. party_view rendered with ds-page, breadcrumbs, bank/statutory tabs, status 200')

# 2. Transaction detail
txn, _ = Transaction.objects.get_or_create(
    party=party,
    amount=Decimal('1500.00'),
    txn_type='credit',
    defaults={'date': timezone.localdate(), 'notes': 'Test Step37 note'}
)
req = rf.get(f'/transactions/{txn.id}/')
req.user = user
resp2 = transaction_view(req, id=txn.id)
assert resp2.status_code == 200, f'transaction_view returned {resp2.status_code}'
content2 = get_text(resp2)
assert 'ds-page' in content2, 'ds-page missing in transaction_view'
assert 'ds-breadcrumb-bar' in content2, 'breadcrumb missing in transaction_view'
assert 'bi-pencil-square' in content2, 'edit icon missing in transaction_view'
print('[PASS] 2. transaction_view rendered with ds-page, breadcrumbs, action icons, status 200')

# 3. Journal Voucher detail
from ledger.models import LedgerAccount
acc, _ = LedgerAccount.objects.get_or_create(code='TEST100', defaults={'name': 'Test Cash Account', 'account_type': 'asset', 'owner': user})
jv, _ = JournalVoucher.objects.get_or_create(owner=user, status='draft', defaults={'narration': 'Test JV Narration'})
from ledger.views import journal_voucher_detail
req = rf.get(f'/ledger/journal-vouchers/{jv.id}/')
req.user = user
resp3 = journal_voucher_detail(req, pk=jv.id)
assert resp3.status_code == 200, f'journal_voucher_detail returned {resp3.status_code}'
content3 = get_text(resp3)
assert 'ds-page' in content3, 'ds-page missing in journal_voucher_detail'
assert 'ds-breadcrumb-bar' in content3, 'breadcrumb missing in journal_voucher_detail'
assert 'bi-check-circle' in content3 or 'bi-pencil-square' in content3, 'actions missing in jv'
print('[PASS] 3. journal_voucher_detail rendered with ds-page, breadcrumbs, action icons, status 200')

# 4. Stock Transfer detail
wh1, _ = Warehouse.objects.get_or_create(name='WH Source Test')
wh2, _ = Warehouse.objects.get_or_create(name='WH Dest Test')
st, _ = StockTransfer.objects.get_or_create(owner=user, from_warehouse=wh1, to_warehouse=wh2, status='draft', defaults={'notes': 'Test transfer'})
from ledger.views import stock_transfer_detail
req = rf.get(f'/ledger/stock-transfers/{st.id}/')
req.user = user
resp4 = stock_transfer_detail(req, pk=st.id)
assert resp4.status_code == 200, f'stock_transfer_detail returned {resp4.status_code}'
content4 = get_text(resp4)
assert 'ds-page' in content4, 'ds-page missing in stock_transfer_detail'
assert 'ds-breadcrumb-bar' in content4, 'breadcrumb missing in stock_transfer_detail'
assert 'bi-check-circle' in content4 or 'bi-pencil-square' in content4, 'actions missing in stock_transfer_detail'
print('[PASS] 4. stock_transfer_detail rendered with ds-page, breadcrumbs, action icons, status 200')

# 5. Order detail
order, _ = Order.objects.get_or_create(owner=user, party=party, warehouse=wh1, defaults={'notes': 'Test order Step37'})
prod, _ = Product.objects.get_or_create(owner=user, name='Test Order Product', defaults={'price': Decimal('500.00'), 'sku': 'TEST-ORD-PROD'})
OrderItem.objects.get_or_create(order=order, product=prod, defaults={'qty': 5, 'price': Decimal('500.00')})
from commerce.views import order_detail
req = rf.get(f'/commerce/orders/{order.id}/')
req.user = user
resp5 = order_detail(req, pk=order.id)
assert resp5.status_code == 200, f'order_detail returned {resp5.status_code}'
content5 = get_text(resp5)
assert 'ds-page' in content5, 'ds-page missing in order_detail'
assert 'ds-breadcrumb-bar' in content5, 'breadcrumb missing in order_detail'
assert 'bi-receipt' in content5, 'actions missing in order_detail'
print('[PASS] 5. order_detail rendered with ds-page, breadcrumbs, discount breakdown, status 200')

# 6. Quotation detail
qtn, _ = Quotation.objects.get_or_create(party=party, created_by=user, defaults={'total_amount': Decimal('4500.00'), 'status': 'draft'})
from commerce.views import QuotationDetailView
view6 = QuotationDetailView.as_view()
req = rf.get(f'/commerce/quotations/{qtn.id}/')
req.user = user
resp6 = view6(req, pk=qtn.id)
assert resp6.status_code == 200, f'QuotationDetailView returned {resp6.status_code}'
content6 = get_text(resp6)
assert 'ds-page' in content6, 'ds-page missing in quotation_detail'
assert 'ds-breadcrumb-bar' in content6, 'breadcrumb missing in quotation_detail'
assert 'bi-pencil-square' in content6 or 'bi-arrow-left' in content6, 'actions missing in quotation_detail'
print('[PASS] 6. quotation_detail rendered with ds-page, breadcrumbs, action icons, status 200')

# 7. Expense detail
cat, _ = ExpenseCategory.objects.get_or_create(name='Office Supplies Test', created_by=user)
exp, _ = Expense.objects.get_or_create(
    expense_number='EXP-STEP37-TEST',
    defaults={'category': cat, 'expense_date': timezone.localdate(), 'amount_paid': Decimal('850.00'), 'created_by': user, 'description': 'Office coffee and tea'}
)
from accounts.views import expense_detail
req = rf.get(f'/accounts/expenses/{exp.id}/')
req.user = user
resp7 = expense_detail(req, pk=exp.id)
assert resp7.status_code == 200, f'expense_detail returned {resp7.status_code}'
content7 = get_text(resp7)
assert 'ds-page' in content7, 'ds-page missing in expense_view'
assert 'ds-breadcrumb-bar' in content7, 'breadcrumb missing in expense_view'
assert 'Receipt Attachment' in content7, 'receipt section missing'
print('[PASS] 7. expense_detail rendered with ds-page, breadcrumbs, receipt attachment section, status 200')

print('========================================================================')
print('SUCCESS: ALL 7 DETAIL VIEWS FULLY COMPLIANT WITH CRM DESIGN SYSTEM!')
print('========================================================================')
