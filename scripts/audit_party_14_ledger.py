import os, sys
from decimal import Decimal

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from ledger.models import LedgerEntry, LedgerTransaction, LedgerAccount
from commerce.models import Invoice, Payment, Order
from khataapp.models import Party, Transaction

p = Party.objects.get(id=14)
print(f"=== Party 14: {p.name} (ID: {p.id}, Owner: {p.owner_id} - {p.owner.username}) ===")

inv = Invoice.objects.filter(order__party=p).first()
if inv:
    print(f"\n--- Linked Invoice ---")
    print(f"Invoice ID: {inv.id}")
    print(f"Invoice Number: {inv.number}")
    print(f"Invoice Amount: ₹{inv.amount}")
    print(f"Invoice Status: {inv.status}")
    print(f"Created At: {inv.created_at}")
    print(f"Order ID: {inv.order.id}, Total: ₹{inv.order.total_amount()}, Status: {inv.order.status}")

print(f"\n--- Payment Records in commerce.Payment ---")
payments = Payment.objects.filter(invoice__order__party=p).order_by("id")
print(f"Count: {payments.count()}")
for pay in payments:
    print(f"  Payment ID: {pay.id}")
    print(f"    Invoice ID: {pay.invoice_id} ({pay.invoice.number})")
    print(f"    Amount: ₹{pay.amount}")
    print(f"    Method: {pay.method}")
    print(f"    Reference: {pay.reference}")
    print(f"    Note: {repr(pay.note)}")
    print(f"    Is Deleted: {getattr(pay, 'is_deleted', False)}")
    print(f"    Created At: {pay.created_at}")

print(f"\n--- LedgerEntry Records for Party 14 ---")
les = LedgerEntry.objects.filter(party=p).select_related("transaction", "account").order_by("id")
print(f"Count: {les.count()}")
for le in les:
    tx = le.transaction
    print(f"  LedgerEntry ID: {le.id}")
    print(f"    Account: ID {le.account_id} ({le.account.code} - {le.account.name})")
    print(f"    Line No: {le.line_no}")
    print(f"    Debit: ₹{le.debit}")
    print(f"    Credit: ₹{le.credit}")
    print(f"    Entry Created At: {le.created_at}")
    print(f"    -> LedgerTransaction ID: {tx.id}")
    print(f"       Date: {tx.date}")
    print(f"       Voucher Type: {tx.voucher_type}")
    print(f"       Ref Type: {tx.reference_type}")
    print(f"       Ref ID: {tx.reference_id}")
    print(f"       Ref No: {tx.reference_no}")
    print(f"       Total Debit: ₹{tx.total_debit}, Total Credit: ₹{tx.total_credit}")
    print(f"       Narration: {repr(tx.narration)}")
    print(f"       Txn Created At: {tx.created_at}")

