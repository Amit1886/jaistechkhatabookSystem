import os, sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from commerce.models import SalesVoucher, Invoice
sv = SalesVoucher.objects.get(invoice_no=9)
inv = Invoice.objects.filter(order__party__owner=sv.party.owner).first()
print(f"SV 9 Owner: {sv.party.owner.username} (ID: {sv.party.owner.id})")
print(f"SV 9 Related Order: {sv.order.id if sv.order else 'None'}")
print(f"Matching Invoice for owner: {inv.id if inv else 'None'}, Number: {inv.number if inv else 'None'}")

