import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.db.models import Sum
from commerce.models import Invoice, Payment, SalesVoucher, Stock
from khataapp.models import Transaction, Party
from wallet.models import Wallet, WalletTransaction
from products.models import Product
from ledger.models import LedgerEntry
from accounts.models import User

print("=== FINAL REGRESSION VERIFICATION ===")
print("1. Invoices count:", Invoice.objects.count(), "(Target: 144)")
all_pay = Payment.objects.all()
pay_sum = all_pay.aggregate(Sum("amount"))["amount__sum"] or 0
print("2. Payments count:", all_pay.count(), f"/ Amount: ₹{pay_sum:.2f}", "(Target: 155 / ₹79,156.36)")
print("3. Wallets count:", Wallet.objects.count(), "(Target: 9)")
print("4. Wallet Transactions count:", WalletTransaction.objects.count(), "(Target: 544)")

shadab_user = User.objects.filter(username="Shadab").first()
shadab_wallet = Wallet.objects.filter(user=shadab_user).first()
if shadab_wallet:
    print(f"5. Shadab wallet balance: ₹{shadab_wallet.balance:.2f} (Target: ₹8,663.80)")
else:
    print("5. Shadab wallet: Not Found")

print("6. Products count:", Product.objects.count(), "(Target: 33)")
print("7. Stock count:", Stock.objects.count(), "(Target: 1 or 100 stock units)")

# Sales Voucher #9
v9 = SalesVoucher.objects.filter(invoice_no=9).first() or SalesVoucher.objects.filter(invoice_no="9").first()
if v9:
    print(f"8. Sales Voucher #9 amount: ₹{v9.total_amount:.2f} (Target: ₹20.00)")
else:
    print("8. Sales Voucher #9: Not Found")

# Trial balance
debit_sum = LedgerEntry.objects.aggregate(Sum("debit"))["debit__sum"] or 0
credit_sum = LedgerEntry.objects.aggregate(Sum("credit"))["credit__sum"] or 0
print(f"9. Trial Balance: Debit = ₹{debit_sum:.2f}, Credit = ₹{credit_sum:.2f}, Balanced: {debit_sum == credit_sum} (Target: ₹154,997.72)")
