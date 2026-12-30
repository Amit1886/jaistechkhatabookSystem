import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from commerce.models import Payment, Invoice
from ledger.models import LedgerTransaction

print("Payments with 4500:")
for p in Payment.objects.filter(amount=4500):
    print(f"  Payment #{p.id}: {p.payment_number}, type={p.payment_type}, cust={p.customer_id}, inv={p.invoice_id}, ref={p.reference_number}")

print("Invoices with 4500:")
for inv in Invoice.objects.filter(amount=4500):
    print(f"  Invoice #{inv.id}: {inv.number}, status={inv.status}")

print("Vouchers with total_debit=4500:")
for v in LedgerTransaction.objects.filter(total_debit=4500):
    print(f"  Voucher #{v.id}: type={v.voucher_type}, ref_type={v.reference_type}, ref_id={v.reference_id}, date={v.date}")
