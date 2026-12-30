import os, sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from decimal import Decimal
from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction, BankImportLog, BankAccountOpeningBalance
from ledger.models import LedgerAccount, LedgerEntry
from bank_import.brs_service import compute_comprehensive_brs

print("=== 1. ALL REGISTERED CONNECTED BANKS ===")
for b in ConnectedBank.objects.all().order_by("id"):
    print(f"ID={b.id:2d} | Code={b.bank_code:10s} | Name={b.name:32s} | Provider={b.provider_type:18s} | Active={b.is_active} | Balance={b.supports_realtime_balance} | Stmts={b.supports_statements} | PayInit={b.supports_payment_initiation}")


print("\n=== 2. ALL BANK CONNECTIONS IN DB ===")
for c in BankConnection.objects.all().order_by("id"):
    print(f"ID={c.id:2d} | Owner={c.owner.username:10s} | Bank={c.bank.name} ({c.bank.bank_code}) | Status={c.status} | ConsentID={c.consent_id} | ConsentValid={c.consent_valid_until} | LastSynced={c.last_synced_at} | AuthCredsConfigured={bool(c.auth_credentials)}")


print("\n=== 3. ALL BANK ACCOUNTS IN DB ===")
for a in BankAccount.objects.all().order_by("id"):
    print(f"ID={a.id:2d} | ConnID={a.connection.id} | Bank={a.connection.bank.bank_code} | Masked={a.account_number_masked:15s} | Holder={a.account_holder_name} | CurrBal={a.current_balance} | AvailBal={a.available_balance} | LedgerAcc={a.ledger_account} | Active={a.is_active}")

print("\n=== 4. HDFC ACCOUNT & BALANCES DEEP DIVE ===")
hdfc_acc = BankAccount.objects.filter(connection__bank__bank_code="HDFC").first()
if hdfc_acc:
    print(f"HDFC BankAccount ID: {hdfc_acc.id}")
    print(f"Account Number Masked: {hdfc_acc.account_number_masked}")
    print(f"Account Holder: {hdfc_acc.account_holder_name}")
    print(f"Current Balance: {hdfc_acc.current_balance}")
    print(f"Available Balance: {hdfc_acc.available_balance}")
    print(f"Opening Balance field: {getattr(hdfc_acc, 'opening_balance', None)}")
    print(f"Balance As Of: {hdfc_acc.balance_as_of}")
    print(f"Connection Status: {hdfc_acc.connection.status}")
    print(f"Connection Auth Credentials: {hdfc_acc.connection.auth_credentials}")
    print(f"Connection Provider: {hdfc_acc.connection.bank.provider_type}")

print("\n=== 5. OPENING BALANCE APPROVALS ===")
for ob in BankAccountOpeningBalance.objects.all():
    print(f"ID={ob.id} | Account={ob.account.account_number_masked} | Amount={ob.amount} | Date={ob.as_of_date} | Status={ob.status} | Ref={ob.reference_note}")

print("\n=== 6. BANK TRANSACTIONS (HDFC & OTHERS) ===")
for t in BankTransaction.objects.all():
    print(f"TxnID={t.id} | Acc={t.account.account_number_masked} | Date={t.transaction_date} | Amt={t.amount} | Type={t.transaction_type} | Status={t.reconciliation_status} | Ref={t.reference_number} | Desc={t.description} | MatchedPayment={t.matched_payment_id} | MatchedLedger={t.matched_ledger_entry_id}")


print("\n=== 7. BANK BOOK LEDGER ENTRIES ===")
bank_gl = LedgerAccount.objects.filter(code="BANK").first()
if bank_gl:
    entries = LedgerEntry.objects.filter(account=bank_gl).order_by("created_at")
    print(f"Bank GL Account: {bank_gl.name} (Code: {bank_gl.code})")
    dr_total = Decimal("0.00")
    cr_total = Decimal("0.00")
    for e in entries:
        dr_total += e.debit
        cr_total += e.credit
        print(f"  Entry #{e.id} | Date={e.created_at} | Dr={e.debit} | Cr={e.credit} | Desc={e.description} | Txn={e.transaction_id}")
    print(f"  Total Bank GL Debit: {dr_total}, Credit: {cr_total}, Net: {dr_total - cr_total}")


print("\n=== 8. CURRENT BRS CALCULATION ===")
if hdfc_acc:
    brs_data = compute_comprehensive_brs(user=hdfc_acc.connection.owner, bank_account_id=hdfc_acc.id)
    for k, v in brs_data.items():
        print(f"  {k}: {v}")
