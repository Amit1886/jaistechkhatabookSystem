import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.db.models import Sum, Count
from decimal import Decimal

# Financial Models
from commerce.models import Invoice, Order, Payment, SalesVoucher
from khataapp.models import Transaction, Party
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder
from products.models import Product

print("=" * 70)
print("FINANCIAL & INVENTORY INTEGRITY READ-ONLY AUDIT")
print("=" * 70)

# 1. Khata Transactions Audit
total_tx = Transaction.objects.count()
give_sum = Transaction.objects.filter(txn_type='give').aggregate(s=Sum('amount'))['s'] or Decimal('0')
got_sum = Transaction.objects.filter(txn_type='got').aggregate(s=Sum('amount'))['s'] or Decimal('0')
print(f"Khata Transactions Count: {total_tx}")
print(f"  Total Given (Debit/Outflow): {give_sum}")
print(f"  Total Received (Credit/Inflow): {got_sum}")

# 2. Commerce Invoices vs Payments
total_invoices = Invoice.objects.count()
invoices_sum = Invoice.objects.aggregate(s=Sum('amount'))['s'] or Decimal('0')
paid_invoices_count = Invoice.objects.filter(status='paid').count()
unpaid_invoices_count = Invoice.objects.filter(status='unpaid').count()
print(f"\nCommerce Invoices Count: {total_invoices}")
print(f"  Total Invoiced Amount: {invoices_sum}")
print(f"  Status Paid: {paid_invoices_count}, Unpaid: {unpaid_invoices_count}")

# 3. Commerce Payments
total_payments = Payment.objects.count()
payments_sum = Payment.objects.aggregate(s=Sum('amount'))['s'] or Decimal('0')
print(f"\nCommerce Payments Count: {total_payments}")
print(f"  Total Recorded Payments: {payments_sum}")

# 4. Central Wallet Reconciliation
wallets = Wallet.objects.all()
print(f"\nCentral Wallets Count: {wallets.count()}")
for w in wallets:
    credits_sum = WalletTransaction.objects.filter(wallet=w, entry_type='credit').aggregate(s=Sum('amount_paise'))['s'] or 0
    debits_sum = WalletTransaction.objects.filter(wallet=w, entry_type='debit').aggregate(s=Sum('amount_paise'))['s'] or 0
    net_ledger = credits_sum - debits_sum
    print(f"  Wallet #{w.id} (User: {w.user.username}): Balance={w.balance_rupees} (Paise: {w.balance_paise}), Credits={Decimal(credits_sum)/100}, Debits={Decimal(debits_sum)/100}, Net={Decimal(net_ledger)/100}")


# 5. Inventory & Products
prods = Product.objects.count()
active_prods = Product.objects.filter(is_active=True).count()
print(f"\nInventory Products Count: {prods} (Active: {active_prods})")
try:
    from commerce.models import Stock
    total_stock = Stock.objects.aggregate(s=Sum('quantity'))['s'] or 0
    print(f"  Total Commerce Stock Quantity: {total_stock}")
except Exception as e:
    print(f"  Stock aggregation info: {e}")

# 6. Sales Voucher 9
v9 = SalesVoucher.objects.filter(invoice_no=9).first()
if v9:
    print(f"\nSales Voucher #9 Verification:")
    print(f"  Invoice No: {v9.invoice_no}")
    print(f"  Amount: {v9.total_amount}")
    print(f"  Party: {v9.party.name if v9.party else None}")
    print(f"  Order: {v9.order_id}")
    print(f"  Items: {v9.items.count()}")
    for it in v9.items.all():
        print(f"    Item: {it.product.name if it.product else None}, Qty: {it.qty}, Rate: {it.rate}")
else:
    print("\nSales Voucher #9: NOT FOUND")
