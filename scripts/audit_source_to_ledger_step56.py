import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.db.models import Sum, Count
from decimal import Decimal
from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount
from commerce.models import Invoice, Payment, Order
from accounts.models import Expense
from khataapp.models import Party

print("======================================================================")
print("COMPREHENSIVE SOURCE-TO-LEDGER AUDIT (GLOBAL ERP)")
print("======================================================================")

# 1. Total Invoices vs Sales Vouchers
invoices = Invoice.objects.all()
inv_count = invoices.count()
inv_total = invoices.aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")

sales_vouchers = LedgerTransaction.objects.filter(voucher_type="sales_invoice")
sales_v_count = sales_vouchers.count()
sales_entries = LedgerEntry.objects.filter(transaction__in=sales_vouchers, account__code__in=["SALES", "OUTPUT_GST"])
sales_total = sales_entries.aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")

print(f"1. SALES / INVOICES:")
print(f"   Invoices Total: Count={inv_count}, Amount=₹{inv_total}")
print(f"   Sales Vouchers: Count={sales_v_count}, Credit Total=₹{sales_total}")

# 2. Payments vs Receipt Vouchers
payments = Payment.objects.filter(is_deleted=False)
pay_count = payments.count()
pay_total = payments.aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")

receipt_vouchers = LedgerTransaction.objects.filter(voucher_type="receipt")
rcpt_v_count = receipt_vouchers.count()
rcpt_entries = LedgerEntry.objects.filter(transaction__in=receipt_vouchers, account__code__in=["BANK", "CASH"])
rcpt_total = rcpt_entries.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")

print(f"\n2. PAYMENTS / RECEIPTS:")
print(f"   Non-deleted Payments: Count={pay_count}, Amount=₹{pay_total}")
print(f"   Receipt Vouchers:     Count={rcpt_v_count}, Debit Total=₹{rcpt_total}")

# 3. Expenses vs Expense Vouchers
expenses = Expense.objects.all()
exp_count = expenses.count()
exp_total = expenses.aggregate(Sum("amount_paid"))["amount_paid__sum"] or Decimal("0.00")

exp_vouchers = LedgerTransaction.objects.filter(voucher_type="expense")
exp_v_count = exp_vouchers.count()
exp_entries = LedgerEntry.objects.filter(transaction__in=exp_vouchers, account__account_type="expense")
exp_total_v = exp_entries.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")

print(f"\n3. EXPENSES:")
print(f"   Expenses Recorded: Count={exp_count}, Amount=₹{exp_total}")
print(f"   Expense Vouchers:  Count={exp_v_count}, Debit Total=₹{exp_total_v}")

# 4. Total Ledger Entries & Global Trial Balance Equality
all_entries = LedgerEntry.objects.all()
total_dr = all_entries.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")
total_cr = all_entries.aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")
tb_diff = abs(total_dr - total_cr)

print(f"\n4. GLOBAL TRIAL BALANCE EQUALITY (ALL TENANTS & USERS):")
print(f"   Total Debit:  ₹{total_dr}")
print(f"   Total Credit: ₹{total_cr}")
print(f"   Discrepancy:  ₹{tb_diff} -> Balanced: {tb_diff == Decimal('0.00')}")

# 5. Voucher Type Breakdown
print("\n5. LEDGER VOUCHER TYPE BREAKDOWN:")
v_breakdown = LedgerTransaction.objects.values("voucher_type").annotate(cnt=Count("id")).order_by("-cnt")
for vb in v_breakdown:
    print(f"   Voucher Type: {vb['voucher_type']:<20} Count: {vb['cnt']}")

