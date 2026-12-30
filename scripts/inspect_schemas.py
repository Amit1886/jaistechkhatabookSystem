import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from commerce.models import OrderItem, Product, Order, Invoice, Payment
from procurement.models import PurchaseInvoice, PurchaseItem, SupplierProduct
from accounts.models import Expense, ExpenseCategory
from ledger.models import StockLedger

print("Product fields:", [f.name for f in Product._meta.fields])
print("OrderItem fields:", [f.name for f in OrderItem._meta.fields])
print("Order fields:", [f.name for f in Order._meta.fields])
print("Invoice fields:", [f.name for f in Invoice._meta.fields])
print("Payment fields:", [f.name for f in Payment._meta.fields])
print("Expense fields:", [f.name for f in Expense._meta.fields])
print("StockLedger fields:", [f.name for f in StockLedger._meta.fields])
print("SupplierProduct fields:", [f.name for f in SupplierProduct._meta.fields])
