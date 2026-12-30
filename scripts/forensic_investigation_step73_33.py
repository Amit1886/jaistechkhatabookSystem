import os
import sys
from decimal import Decimal

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from bank_import.models import BankAccount, BankTransaction, BankImportLog, BankAccountOpeningBalance, BankConnection
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry

print("=== 1. SIX BANK ACCOUNTS & HASHES ===")
for ba in BankAccount.objects.all().order_by('id'):
    gl_code = ba.ledger_account.code if ba.ledger_account else None
    print(f"ID {ba.id}: {ba.connection.bank.bank_code} | Masked: {ba.account_number_masked} | Hash: {ba.account_number_hash} | Active: {ba.is_active} | ConnStatus: {ba.connection.status} | GL: {ba.ledger_account_id} ({gl_code})")

print("\n=== 2. KOTAK #5 FORENSIC TRANSACTIONS ===")
bt_kotak = BankTransaction.objects.filter(account_id=5).order_by('id')
print(f"Total Kotak Txns: {bt_kotak.count()}")
for bt in bt_kotak:
    prov_id = bt.raw_payload.get('provider_transaction_id') if isinstance(bt.raw_payload, dict) else None
    print(f"BT #{bt.id}: Date {bt.transaction_date} | Type: {bt.transaction_type} | Amt: {bt.amount} | Ref: {bt.reference_number} | Status: {bt.reconciliation_status} | MatchedEntry: {bt.matched_ledger_entry_id} | RawProviderId: {prov_id} | Desc: {bt.description}")

print("\n=== 3. REFERENCE UPI20261115992 ACROSS ALL BTs ===")
for bt in BankTransaction.objects.filter(reference_number='UPI20261115992'):
    bank_code = bt.account.connection.bank.bank_code if bt.account and bt.account.connection and bt.account.connection.bank else None
    print(f"BT #{bt.id}: BankAccount: #{bt.account_id} ({bank_code}) | Type: {bt.transaction_type} | Amt: {bt.amount} | Status: {bt.reconciliation_status} | MatchedEntry: {bt.matched_ledger_entry_id}")

print("\n=== 4. GL BALANCES FOR DEDICATED BANK GLs & GL #5 ===")
bank_gl_ids = [5, 173, 174, 175, 176, 177, 178]
for gl_id in bank_gl_ids:
    acc = LedgerAccount.objects.get(id=gl_id)
    entries = LedgerEntry.objects.filter(account=acc)
    dr_tot = sum((e.debit for e in entries), Decimal('0'))
    cr_tot = sum((e.credit for e in entries), Decimal('0'))
    net = dr_tot - cr_tot
    print(f"GL #{acc.id} ({acc.code} - {acc.name}): Dr={dr_tot}, Cr={cr_tot}, NetDr={net}, EntryCount={entries.count()}")
    for e in entries:
        print(f"    Line #{e.id} (Voucher #{e.transaction_id}): Dr {e.debit} | Cr {e.credit} | Desc: {e.description}")

print("\n=== 5. CHECK VOUCHER #405, #406 & ENTRIES #1031-#1034 ===")
for v_id in [405, 406]:
    v = LedgerTransaction.objects.filter(id=v_id).first()
    if v:
        print(f"Voucher #{v.id} ({v.voucher_type}): Date {v.date} | RefType: {v.reference_type} | RefId: {v.reference_id}")
        for e in v.entries.all().order_by('id'):
            print(f"   Entry #{e.id}: GL #{e.account_id} ({e.account.code}) | Dr: {e.debit} | Cr: {e.credit}")
    else:
        print(f"Voucher #{v_id}: NOT FOUND")

print("\n=== 6. BANK IMPORT LOGS & OPENING BALANCES ===")
for bil in BankImportLog.objects.all():
    print(f"ImportLog #{bil.id}: Account #{bil.account_id} | File: {bil.file_name} | Txns: {bil.records_imported} | Status: {bil.status}")

for ob in BankAccountOpeningBalance.objects.all():
    print(f"OpeningBalance #{ob.id}: Account #{ob.account_id} | Amount: {ob.opening_balance} | Date: {ob.effective_date} | Status: {ob.status} | DocRef: {ob.document_reference} | SourceDoc: {ob.source_document} | CreatedBy: {ob.created_by} | ApprovedBy: {ob.approved_by}")


