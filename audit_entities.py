import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from commerce.models import Order, OrderItem, Invoice, Payment, Product
from ledger.models import StockLedger, LedgerAccount
from accounts.models import Expense
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder

# 1. Product #4 links
p4 = Product.objects.get(id=4)
print(f"Product #4: {p4.name}, SKU={p4.sku}, HSN={p4.hsn_code}, GST={p4.gst_rate}, Price={p4.price}, Stock={p4.stock}")
print("Order items with product 4:", list(OrderItem.objects.filter(product=p4).values_list('order_id', flat=True)[:5]))
print("Stock ledger with product 4:", list(StockLedger.objects.filter(product=p4).values_list('id', 'reference_type', 'reference_id')[:5]))

# 2. Expense #14
exp14 = Expense.objects.get(id=14)
print(f"Expense #14: {exp14.expense_number}, amount_paid={exp14.amount_paid}, vendor={exp14.vendor_name}, category={exp14.category}, payment_mode={exp14.payment_mode}")
print("Expense fields:", [f.name for f in exp14._meta.fields])

# 3. WalletTxn #546
wt546 = WalletTransaction.objects.get(id=546)
print(f"WalletTxn #546: amount={wt546.amount}, type={wt546.entry_type}, service_code={wt546.service_code}, wallet={wt546.wallet_id}")
print("WalletTxn fields:", [f.name for f in wt546._meta.fields])
print("Wallet #1 txns count:", WalletTransaction.objects.filter(wallet_id=1).count())
print("Wallet #1 credit txns:", list(WalletTransaction.objects.filter(wallet_id=1, entry_type='credit').values('id', 'amount', 'service_code')[:5]))
print("WalletRechargeOrder count:", WalletRechargeOrder.objects.count())
if WalletRechargeOrder.objects.exists():
    print("Recharge orders:", list(WalletRechargeOrder.objects.values('id', 'wallet_id', 'amount', 'status')[:5]))

# 4. GL Inventory account
inv_gl = LedgerAccount.objects.filter(code__icontains="INVENTORY").first()
print("Inventory GL:", inv_gl)

