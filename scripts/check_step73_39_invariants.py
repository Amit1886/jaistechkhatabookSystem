import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from bank_import.models import BankAccount, BankTransaction
from ledger.models import LedgerAccount, LedgerEntry, LedgerTransaction
from django.db.models import Sum

print('=== STEP 73.39 INVARIANT VERIFICATION ===')

# 1. Bank Transaction #1
bt1 = BankTransaction.objects.filter(id=1).first()
if bt1:
    print(f'BT#1: id={bt1.id}, amount={bt1.amount}, type={bt1.transaction_type}, recon_status={bt1.reconciliation_status}, matched_ledger_entry={bt1.matched_ledger_entry_id}, ref={bt1.reference_number}')
else:
    print('BT#1 not found')

# 2. GL Accounts
for aid in [5, 173, 174, 175]:
    acc = LedgerAccount.objects.filter(id=aid).first()
    if acc:
        print(f'GL #{aid}: code={acc.code}, name="{acc.name}", account_type={getattr(acc, "account_type", None)}')
    else:
        print(f'GL #{aid}: NOT FOUND')

# 3. Bank Account Mappings
for ba in BankAccount.objects.filter(id__in=[1, 4, 5, 6, 17, 18]):
    print(f'Bank Account #{ba.id}: masked="{ba.account_number_masked}", holder="{ba.account_holder_name}", ledger_account_id={ba.ledger_account_id}')

# 4. Vouchers 405 and 406
v405 = LedgerTransaction.objects.filter(id=405).first()
v406 = LedgerTransaction.objects.filter(id=406).first()
print(f'Voucher #405: ref_no={v405.reference_no if v405 else None}, type={v405.voucher_type if v405 else None}, narration="{v405.narration if v405 else None}"')
print(f'Voucher #406: ref_no={v406.reference_no if v406 else None}, type={v406.voucher_type if v406 else None}, narration="{v406.narration if v406 else None}"')

# 5. Ledger Entries 1031-1034
entries = LedgerEntry.objects.filter(id__in=[1031, 1032, 1033, 1034])
for e in entries:
    print(f'Entry #{e.id}: txn_id={e.transaction_id}, account_id={e.account_id}, debit={e.debit}, credit={e.credit}, desc="{e.description}"')

# 6. Combined Bank Asset
gl5_dr = LedgerEntry.objects.filter(account_id=5).aggregate(d=Sum('debit'), c=Sum('credit'))
gl174_dr = LedgerEntry.objects.filter(account_id=174).aggregate(d=Sum('debit'), c=Sum('credit'))
net_gl5 = (gl5_dr['d'] or 0) - (gl5_dr['c'] or 0)
net_gl174 = (gl174_dr['d'] or 0) - (gl174_dr['c'] or 0)
print(f'GL 5 Net: {net_gl5}, GL 174 Net: {net_gl174}, Combined: {net_gl5 + net_gl174}')

# 7. IDFC Zero Amount Flagged
idfc_zero = BankTransaction.objects.filter(account_id=6, reconciliation_notes__icontains='PARSER_DEFECT_ZERO_AMOUNT').count()
print(f'IDFC #6 zero-amount flagged records: {idfc_zero}')


