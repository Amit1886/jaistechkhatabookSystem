import os, sys
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from commerce.models import Invoice, Payment, Order
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount
from khataapp.models import Transaction, Party
from accounts.models import Expense, User
from django.db.models import Sum, Count

print("=== 1. SOURCE TO LEDGER TRACING ===")
# Check sales invoices
invoices_count = Invoice.objects.count()
inv_vouchers = LedgerTransaction.objects.filter(voucher_type='sales_invoice').count()
print(f"Commerce Invoices: {invoices_count} | Ledger Sales Vouchers: {inv_vouchers}")

# Check payments
payments_count = Payment.objects.count()
pay_vouchers = LedgerTransaction.objects.filter(voucher_type='receipt').count()
print(f"Commerce Payments: {payments_count} | Ledger Receipt Vouchers: {pay_vouchers}")

# Check expenses
expenses_count = Expense.objects.count()
exp_vouchers = LedgerTransaction.objects.filter(voucher_type='expense').count()
print(f"Accounts Expenses: {expenses_count} | Ledger Expense Vouchers: {exp_vouchers}")

# Total transactions
total_src = invoices_count + payments_count + expenses_count + 1 # 1 manual payment voucher
total_ledg = LedgerTransaction.objects.count()
print(f"Sum of Sources ({total_src}) vs Total Ledger Transactions ({total_ledg}): Delta = {total_src - total_ledg}")

print("\n=== 2. DISTINCT VOUCHER TYPES IN LEDGER ===")
v_types = LedgerTransaction.objects.values('voucher_type').annotate(cnt=Count('id'), total_dr=Sum('entries__debit'), total_cr=Sum('entries__credit'))
for vt in v_types:
    print(f"  Voucher Type: {vt['voucher_type']:<15} | Count: {vt['cnt']:<5} | Debit: {vt['total_dr']:<12} | Credit: {vt['total_cr']:<12}")

print("\n=== 3. PARTY BILLING VS OUTSTANDING ===")
# Test parties
for p in Party.objects.filter(orders__invoice__isnull=False).distinct()[:8]:
    inv_sum = Invoice.objects.filter(order__party=p).aggregate(Sum('amount'))['amount__sum'] or 0
    pay_sum = Payment.objects.filter(invoice__order__party=p, is_deleted=False).aggregate(Sum('amount'))['amount__sum'] or 0
    bal = inv_sum - pay_sum
    # Ledger balance for this party
    ledg_party_acc = LedgerAccount.objects.filter(party=p).first()
    if ledg_party_acc:
        l_dr = LedgerEntry.objects.filter(account=ledg_party_acc).aggregate(Sum('debit'))['debit__sum'] or 0
        l_cr = LedgerEntry.objects.filter(account=ledg_party_acc).aggregate(Sum('credit'))['credit__sum'] or 0
        l_bal = l_dr - l_cr
    else:
        l_bal = "No Account"
    print(f"  Party: {p.name:<25} | Invoiced: {inv_sum:<10} | Paid: {pay_sum:<10} | Math Bakaya: {bal:<10} | Ledger Balance: {l_bal}")

