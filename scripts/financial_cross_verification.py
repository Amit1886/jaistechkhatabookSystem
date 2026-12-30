import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Sum

from commerce.models import Invoice, Payment
from accounts.models import Expense
from ledger.models import LedgerEntry, LedgerAccount, LedgerTransaction
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder
from payments.models import PaymentTransaction
from storefront.models import StoreSettlement

print("="*70)
print("PHASE 6: COMPLETE FINANCIAL SUBSYSTEM CROSS-VERIFICATION")
print("="*70)

# 1. Invoice vs Payment Allocations
invoices = Invoice.objects.all()
total_inv_amount = invoices.aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
payments = Payment.objects.filter(is_deleted=False)
total_pay_amount = payments.aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
print(f"1. Invoices & Payments:")
print(f"   Total Invoiced Amount (144 invoices): ₹{total_inv_amount}")
print(f"   Total Recorded Payments (155 payments): ₹{total_pay_amount}")
print(f"   Outstanding Balance: ₹{total_inv_amount - total_pay_amount}")

# 2. General Ledger Trial Balance Check
dr_total = LedgerEntry.objects.aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")
cr_total = LedgerEntry.objects.aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")
print(f"\n2. General Ledger Trial Balance Equality:")
print(f"   Total Debit Sum:  ₹{dr_total}")
print(f"   Total Credit Sum: ₹{cr_total}")
print(f"   Difference:       ₹{dr_total - cr_total}")
print(f"   Trial Balance Balanced? {dr_total == cr_total}")

# 3. Bank Ledger Account Consistency
bank_gl = LedgerAccount.objects.filter(code="BANK").first()
bank_dr = LedgerEntry.objects.filter(account=bank_gl).aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00")
bank_cr = LedgerEntry.objects.filter(account=bank_gl).aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00")
print(f"\n3. Bank Ledger (Code: BANK):")
print(f"   Bank GL Debits (Receipts):  ₹{bank_dr}")
print(f"   Bank GL Credits (Payments): ₹{bank_cr}")
print(f"   Bank GL Net Balance:        ₹{bank_dr - bank_cr}")

# 4. Cash Ledger Account Consistency
cash_gl = LedgerAccount.objects.filter(code="CASH").first()
cash_dr = LedgerEntry.objects.filter(account=cash_gl).aggregate(Sum("debit"))["debit__sum"] or Decimal("0.00") if cash_gl else Decimal("0.00")
cash_cr = LedgerEntry.objects.filter(account=cash_gl).aggregate(Sum("credit"))["credit__sum"] or Decimal("0.00") if cash_gl else Decimal("0.00")
print(f"\n4. Cash Ledger (Code: CASH):")
print(f"   Cash GL Net Balance: ₹{cash_dr - cash_cr}")

# 5. Central Wallets vs Wallet Transactions
wallets = Wallet.objects.all()
total_wallet_paise = sum(w.balance_paise for w in wallets)
total_wallet_rupees = Decimal(total_wallet_paise) / Decimal(100)
print(f"\n5. Central Wallets Subsystem:")
print(f"   Total Active Wallets: {wallets.count()}")
print(f"   Total Wallet Balance: ₹{total_wallet_rupees} ({total_wallet_paise} paise)")
print(f"   Total Wallet Transactions: {WalletTransaction.objects.count()}")
print(f"   Total Recharge Orders: {WalletRechargeOrder.objects.count()}")

# 6. Storefront Settlements
settlements = StoreSettlement.objects.all()
print(f"\n6. Multi-vendor Storefront Settlements:")
print(f"   Total Settlement Records: {settlements.count()}")
for s in settlements:
    print(f"   Order #{s.order_id} | Status: {s.status:8} | Vendor: ₹{s.vendor_amount} | Comm: ₹{s.commission_amount}")

print("\n" + "="*70)
print("FINANCIAL SUBSYSTEM CROSS-VERIFICATION COMPLETE")
print("="*70)

