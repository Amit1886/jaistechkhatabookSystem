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

print("=== CHECKING FINANCIAL AUDIT INVARIANTS ===")
print("Khata Parties:", Party.objects.count())
print("Khata Transactions:", Transaction.objects.count())
print("Invoices count:", Invoice.objects.count())
print("Commerce Payments count:", Payment.objects.count())
print("Wallets count:", Wallet.objects.count())
print("Wallet Transactions count:", WalletTransaction.objects.count())
print("Products count:", Product.objects.count())
print("Stock count:", Stock.objects.count())

# Check Sales Voucher #9 (invoice_no is primary key)
v9 = SalesVoucher.objects.filter(invoice_no=9).first() or SalesVoucher.objects.filter(invoice_no="9").first()
if v9:
    print(f"Sales Voucher invoice_no={v9.invoice_no}: total_amount={v9.total_amount}")
else:
    print("All Sales Vouchers:", list(SalesVoucher.objects.values("invoice_no", "total_amount")))

# Check Trial Balance Invariant (Debits == Credits)
debit_sum = LedgerEntry.objects.aggregate(Sum("debit"))["debit__sum"] or 0
credit_sum = LedgerEntry.objects.aggregate(Sum("credit"))["credit__sum"] or 0
print(f"Ledger Total Debit: {debit_sum}")
print(f"Ledger Total Credit: {credit_sum}")
print(f"Ledger Invariant Balanced: {debit_sum == credit_sum}")
