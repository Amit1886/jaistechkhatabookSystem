import os, sys, django
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from bank_import.models import BankTransaction, BankAccount, BankConnection, BankImportLog
from ledger.models import LedgerTransaction, LedgerEntry
from commerce.models import Invoice, Payment
from khataapp.models import Transaction as KhataTransaction, Party
from django.db.models import Sum

print("=== QUESTION A: Bank Transactions #24 and #27 ===")
for tid in [24, 27]:
    bt = BankTransaction.objects.filter(id=tid).select_related("account", "account__connection", "matched_ledger_entry").first()
    if not bt:
        print(f"BT #{tid} NOT FOUND")
        continue
    print(f"BT #{tid}:")
    print(f"  Account: id={bt.account_id}, holder={bt.account.account_holder_name if bt.account else None}, num={bt.account.account_number_masked if bt.account else None}")
    print(f"  Connection: id={bt.account.connection_id if bt.account else None}, bank={bt.account.connection.bank.name if (bt.account and bt.account.connection and bt.account.connection.bank) else None}")
    print(f"  Date: txn={bt.transaction_date}, val={bt.value_date}")
    print(f"  Amount: {bt.amount} ({bt.transaction_type})")
    print(f"  Ref: '{bt.reference_number}'")
    print(f"  Desc: '{bt.description}'")
    print(f"  Raw payload: {bt.raw_payload}")
    print(f"  Recon status: {bt.reconciliation_status}, notes: {bt.reconciliation_notes}")
    print(f"  Matched ledger entry: {bt.matched_ledger_entry_id}")
    if bt.matched_ledger_entry:
        le = bt.matched_ledger_entry
        print(f"    LE #{le.id}: LT #{le.transaction_id}, Account={le.account.name if le.account else None}, Dr={le.debit}, Cr={le.credit}")
        if le.transaction:
            lt = le.transaction
            print(f"    LT #{lt.id}: Voucher={lt.voucher_type}, ref_type={lt.reference_type}, ref_id={lt.reference_id}, narration={lt.narration}")

print("\n=== QUESTION B: Bank Transactions #21 and #22 ===")
for tid in [21, 22]:
    bt = BankTransaction.objects.filter(id=tid).select_related("account", "account__connection", "matched_ledger_entry").first()
    if not bt:
        print(f"BT #{tid} NOT FOUND")
        continue
    print(f"BT #{tid}:")
    print(f"  Account: {bt.account_id}, Ref: '{bt.reference_number}', Amount: {bt.amount} ({bt.transaction_type})")
    print(f"  Desc: '{bt.description}'")
    print(f"  Matched LE: {bt.matched_ledger_entry_id}")
    if bt.matched_ledger_entry:
        le = bt.matched_ledger_entry
        lt = le.transaction
        print(f"    LT #{lt.id}: Voucher={lt.voucher_type}, ref_type={lt.reference_type}, ref_id={lt.reference_id}")
        if lt.reference_type == "khataapp.Transaction" and lt.reference_id:
            kt = KhataTransaction.objects.filter(id=lt.reference_id).select_related("party").first()
            if kt:
                print(f"    KhataTransaction #{kt.id}: Amount={kt.amount}, txn_type={kt.txn_type}, date={kt.date}, notes={kt.notes}, receipt={kt.receipt}")
                p = kt.party
                print(f"      Party #{p.id if p else None}: Name='{p.name if p else None}', party_type='{getattr(p, 'party_type', None)}', mobile='{getattr(p, 'mobile', None)}'")

print("\n=== QUESTION C: Invoice #1 and BT #24 Relationship ===")
inv1 = Invoice.objects.filter(id=1).first()
if inv1:
    print(f"Invoice #1: number={inv1.number}, amount={inv1.amount}, status={inv1.status}, order_id={inv1.order_id}")
    pays = Payment.objects.filter(invoice=inv1)
    print(f"  Linked Payments for Invoice #1 ({pays.count()} found):")
    for p in pays:
        print(f"    Payment #{p.id}: amount={p.amount}, method={p.method}, ref='{p.reference}', date={p.created_at}")
        # Check if payment links to BT 24
        bts = BankTransaction.objects.filter(matched_payment=p)
        print(f"      Matched BTs: {[b.id for b in bts]}")
else:
    print("Invoice #1 not found")

bt24 = BankTransaction.objects.filter(id=24).first()
if bt24:
    print(f"BT #24 matched_invoice: {bt24.matched_invoice_id}, matched_payment: {bt24.matched_payment_id}")

print("\n=== QUESTION D: BRS Reconciliation Variance ===")
from bank_import.models import BankAccount
for ba in BankAccount.objects.all():
    txns = BankTransaction.objects.filter(account=ba)
    matched_txns = txns.filter(reconciliation_status="matched")
    unmatched_txns = txns.filter(reconciliation_status__in=["unreconciled", "pending", "manual_review"])
    matched_credits = matched_txns.filter(transaction_type="credit").aggregate(s=Sum("amount"))["s"] or 0
    matched_debits = matched_txns.filter(transaction_type="debit").aggregate(s=Sum("amount"))["s"] or 0
    unmatched_credits = unmatched_txns.filter(transaction_type="credit").aggregate(s=Sum("amount"))["s"] or 0
    unmatched_debits = unmatched_txns.filter(transaction_type="debit").aggregate(s=Sum("amount"))["s"] or 0
    total_txns = txns.count()
    print(f"BankAccount #{ba.id} ({ba.account_holder_name} - {ba.account_number_masked}):")
    print(f"  Current DB Balance: {ba.current_balance}")
    print(f"  Txn Count: total={total_txns}, matched={matched_txns.count()}, unmatched={unmatched_txns.count()}")
    print(f"  Matched: credits={matched_credits}, debits={matched_debits}, net={matched_credits - matched_debits}")
    print(f"  Unmatched: credits={unmatched_credits}, debits={unmatched_debits}, net={unmatched_credits - unmatched_debits}")
