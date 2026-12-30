import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from commerce.models import Product, Order, OrderItem, Invoice, Payment, Category, SalesVoucher
from procurement.models import PurchaseInvoice, PurchaseItem, PurchaseDraft
from accounts.models import Expense, ExpenseCategory
from khataapp.models import Party
from ledger.models import StockLedger, LedgerAccount, LedgerTransaction, LedgerEntry, ReturnNote, ReturnNoteItem

print("=" * 80)
print("CORE MODEL COUNTS AND INSTANCE STRUCTURE")
print("=" * 80)
print(f"Products (commerce.Product): {Product.objects.count()}")
print(f"Categories (commerce.Category): {Category.objects.count()}")
print(f"Parties (khataapp.Party): {Party.objects.count()} (Customers: {Party.objects.filter(party_type='customer').count()}, Suppliers: {Party.objects.filter(party_type='supplier').count()})")
print(f"Orders (commerce.Order): {Order.objects.count()}")
print(f"OrderItems (commerce.OrderItem): {OrderItem.objects.count()}")
print(f"Invoices (commerce.Invoice): {Invoice.objects.count()}")
print(f"Payments (commerce.Payment): {Payment.objects.count()}")
print(f"Sales Vouchers (commerce.SalesVoucher): {SalesVoucher.objects.count()}")
print(f"Purchase Invoices (procurement.PurchaseInvoice): {PurchaseInvoice.objects.count()}")
print(f"Purchase Items (procurement.PurchaseItem): {PurchaseItem.objects.count()}")
print(f"Stock Ledger Entries (ledger.StockLedger): {StockLedger.objects.count()}")
print(f"Expenses (accounts.Expense): {Expense.objects.count()}")
print(f"Expense Categories (accounts.ExpenseCategory): {ExpenseCategory.objects.count()}")
print(f"Return Notes (ledger.ReturnNote): {ReturnNote.objects.count()}")
print(f"Return Note Items (ledger.ReturnNoteItem): {ReturnNoteItem.objects.count()}")
print(f"GL Accounts (ledger.LedgerAccount): {LedgerAccount.objects.count()}")
print(f"GL Transactions (ledger.LedgerTransaction): {LedgerTransaction.objects.count()}")
print(f"GL Entries (ledger.LedgerEntry): {LedgerEntry.objects.count()}")

print("\n" * 2)
print("=" * 80)
print("INSPECTING SAMPLE RECORDS")
print("=" * 80)
if Product.objects.exists():
    p = Product.objects.first()
    print("Sample Product fields:", [f.name for f in p._meta.fields])
    print(f"  Sample Product: id={p.id}, name={p.name}, sku={getattr(p, 'sku', 'N/A')}, cost={getattr(p, 'cost_price', 'N/A')}, price={getattr(p, 'price', 'N/A')}, stock={getattr(p, 'stock', 'N/A')}")

if OrderItem.objects.exists():
    oi = OrderItem.objects.first()
    print("Sample OrderItem fields:", [f.name for f in oi._meta.fields])

if PurchaseInvoice.objects.exists():
    pi = PurchaseInvoice.objects.first()
    print("Sample PurchaseInvoice fields:", [f.name for f in pi._meta.fields])

if PurchaseItem.objects.exists():
    pitm = PurchaseItem.objects.first()
    print("Sample PurchaseItem fields:", [f.name for f in pitm._meta.fields])

if StockLedger.objects.exists():
    sl = StockLedger.objects.first()
    print("Sample StockLedger fields:", [f.name for f in sl._meta.fields])
    print(f"  Sample StockLedger: id={sl.id}, prod={sl.product_id}, qty={sl.quantity}, type={sl.entry_type}, ref_type={sl.reference_type}, ref_id={sl.reference_id}")
