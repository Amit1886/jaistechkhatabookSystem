import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from commerce.models import Invoice, Payment
from django.contrib.auth import get_user_model
from django.db.models import Count, Sum

User = get_user_model()

print("=== TOTAL INVOICES IN DATABASE ===")
total_invoices = Invoice.objects.count()
total_inv_amt = Invoice.objects.aggregate(Sum("amount"))["amount__sum"]
print(f"Total Invoices: {total_invoices}, Amount: {total_inv_amt}")

print("\n=== INVOICES GROUPED BY OWNER (order__owner) ===")
by_owner = Invoice.objects.values("order__owner__username", "order__owner__id").annotate(cnt=Count("id"), total=Sum("amount"))
for o in by_owner:
    print(f"User: {o['order__owner__username']} (ID: {o['order__owner__id']}) -> Count: {o['cnt']}, Total: {o['total']}")

print("\n=== TOTAL PAYMENTS IN DATABASE ===")
total_payments = Payment.objects.count()
total_pay_amt = Payment.objects.aggregate(Sum("amount"))["amount__sum"]
print(f"Total Payments: {total_payments}, Amount: {total_pay_amt}")

print("\n=== PAYMENTS GROUPED BY OWNER (invoice__order__owner) ===")
by_pay_owner = Payment.objects.values("invoice__order__owner__username", "invoice__order__owner__id").annotate(cnt=Count("id"), total=Sum("amount"))
for po in by_pay_owner:
    print(f"User: {po['invoice__order__owner__username']} (ID: {po['invoice__order__owner__id']}) -> Count: {po['cnt']}, Total: {po['total']}")

