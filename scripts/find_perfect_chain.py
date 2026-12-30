import os
import sys
import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.contrib.auth import get_user_model
from commerce.models import Invoice, Payment
from ledger.models import LedgerTransaction, StockLedger

u = get_user_model().objects.get(username="Shadab")
invs = Invoice.objects.filter(order__owner=u, payments__isnull=False)
print("Invoices with payments owned by Shadab:", invs.count())

for inv in invs[:10]:
    p = inv.payments.first()
    lt_inv = LedgerTransaction.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).first()
    lt_pay = LedgerTransaction.objects.filter(reference_type="commerce.Payment", reference_id=p.id).first() if p else None
    sl = StockLedger.objects.filter(reference_type="commerce.Invoice", reference_id=inv.id).first()
    order = inv.order
    items = list(order.items.all()) if order else []
    print(f"Inv #{inv.id} ({inv.number}): Order #{order.id if order else 'None'}, Party: {order.party_id if order else 'None'}, Pay #{p.id if p else 'None'} ({p.amount if p else 0} via {p.method if p else 'N/A'}), LT_Inv: {lt_inv.id if lt_inv else 'None'}, LT_Pay: {lt_pay.id if lt_pay else 'None'}, Stock: {sl.id if sl else 'None'} ({sl.product.name if sl else 'None'})")
