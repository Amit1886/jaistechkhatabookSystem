import os, sys, django
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()
from django.contrib.auth import get_user_model
from bank_import.models import BankTransaction
from bank_import.transaction_lineage import TransactionLineageService

User = get_user_model()
user = User.objects.first()

for tid in [21, 22, 24, 27]:
    txn = BankTransaction.objects.get(id=tid)
    lin = TransactionLineageService.get_bank_transaction_lineage(txn, user)
    lt_info = lin.get("ledger_transaction") or {}
    lt_id = lt_info.get("id")
    docs = lin.get("source_documents", [])
    jes = lin.get("journal_entries", [])
    print(f"TXN #{tid} ({txn.reference_number}): LT={lt_id}, Docs={len(docs)}, JE={len(jes)}")
    for d in docs:
        print(f"  Doc: {d['type']} #{d['id']} Ref={d['reference']} Party={d['party']}")


