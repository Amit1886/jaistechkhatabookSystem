import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from commerce.models import Order, OrderItem, Invoice, Payment, Product
from procurement.models import PurchaseInvoice, PurchaseItem
from accounts.models import Expense, ExpenseCategory
from ledger.models import StockLedger, LedgerTransaction, LedgerEntry

print(f"Orders: {Order.objects.count()} (types: {set(Order.objects.values_list('order_type', flat=True))})")
print(f"OrderItems: {OrderItem.objects.count()}")
print(f"Invoices: {Invoice.objects.count()}")
print(f"Payments: {Payment.objects.count()}")
print(f"Products: {Product.objects.count()}")
print(f"PurchaseInvoices: {PurchaseInvoice.objects.count()}")
print(f"PurchaseItems: {PurchaseItem.objects.count()}")
print(f"Expenses: {Expense.objects.count()}")
print(f"StockLedger entries: {StockLedger.objects.count()}")

