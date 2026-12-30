import os, sys
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from commerce.models import Invoice, Payment, Order, SalesVoucher
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount, Receipt, JournalVoucher
from khataapp.models import Transaction, Party
from accounts.models import Expense, User
from django.db.models import Sum

print('=== VOUCHER AND LEDGER RECONCILIATION ===')
print('LedgerTransaction count:', LedgerTransaction.objects.count())
print('Voucher types in LedgerTransaction:')
for vt in LedgerTransaction.objects.values('voucher_type').distinct():
    c = LedgerTransaction.objects.filter(voucher_type=vt['voucher_type']).count()
    print(f"  {vt['voucher_type']}: {c}")

print('\nLedgerEntry sum Debit vs Credit:')
debit_sum = LedgerEntry.objects.aggregate(Sum('debit'))['debit__sum']
credit_sum = LedgerEntry.objects.aggregate(Sum('credit'))['credit__sum']
print(f'  Total Debits: {debit_sum}')
print(f'  Total Credits: {credit_sum}')
print(f'  Trial Balance Discrepancy: {debit_sum - credit_sum}')

