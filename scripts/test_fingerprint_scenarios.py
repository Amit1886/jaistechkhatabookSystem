import os, sys
import hashlib
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from bank_import.models import BankAccount, BankTransaction

def compute_fingerprint(account_id, date_str, amount, txn_type, ref_num, description):
    desc_clean = (description or "").strip()
    seed = f"{account_id}|{date_str}|{amount}|{txn_type}|{ref_num}|{desc_clean}"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:32]

print("=== TESTING TRANSACTION FINGERPRINT SCENARIOS ===")

# Scenario 1: Same statement row recomputed
fp1 = compute_fingerprint(1, "2026-11-15", Decimal("1250.00"), "credit", "UPI123", "UPI-COLLECT")
fp2 = compute_fingerprint(1, "2026-11-15", Decimal("1250.00"), "credit", "UPI123", "UPI-COLLECT")
print(f"1. Identical row: Same hash? {fp1 == fp2} ({fp1})")

# Scenario 2: Same UTR with different amount (e.g. partial refund or split)
fp3 = compute_fingerprint(1, "2026-11-15", Decimal("500.00"), "credit", "UPI123", "UPI-COLLECT")
print(f"2. Same UTR, different amount: Different hash? {fp1 != fp3} ({fp3})")

# Scenario 3: Same amount and date with different UTR
fp4 = compute_fingerprint(1, "2026-11-15", Decimal("1250.00"), "credit", "UPI456", "UPI-COLLECT")
print(f"3. Same amount/date, different UTR: Different hash? {fp1 != fp4} ({fp4})")

# Scenario 4: Different narration formatting (whitespace stripping)
fp5 = compute_fingerprint(1, "2026-11-15", Decimal("1250.00"), "credit", "UPI123", "  UPI-COLLECT  ")
print(f"4. Whitespace trimming stability: Same hash? {fp1 == fp5}")

# Scenario 5: Missing reference (blank UTR)
fp6a = compute_fingerprint(1, "2026-11-15", Decimal("100.00"), "debit", "", "ATM CASH WITHDRAWAL")
fp6b = compute_fingerprint(1, "2026-11-15", Decimal("100.00"), "debit", "", "ATM CASH WITHDRAWAL")
fp6c = compute_fingerprint(1, "2026-11-15", Decimal("100.00"), "debit", "", "CHEQUE CLEARING")
print(f"5. Blank reference: Same desc identical? {fp6a == fp6b}, Different desc different? {fp6a != fp6c}")

# Scenario 6: Two legitimate transactions with identical amounts on same day
# (In real life, two ₹500 ATM withdrawals on the same day usually have different timestamps or distinct sequence/narrations)
fp7a = compute_fingerprint(1, "2026-11-15", Decimal("500.00"), "debit", "REF001", "ATM WITHDRAWAL 1")
fp7b = compute_fingerprint(1, "2026-11-15", Decimal("500.00"), "debit", "REF002", "ATM WITHDRAWAL 2")
print(f"6. Identical amounts, distinct references: Different hash? {fp7a != fp7b}")

# Scenario 7: Different bank accounts with otherwise identical rows
fp8a = compute_fingerprint(1, "2026-11-15", Decimal("1000.00"), "credit", "NEFT999", "SALARY DEPOSIT")
fp8b = compute_fingerprint(2, "2026-11-15", Decimal("1000.00"), "credit", "NEFT999", "SALARY DEPOSIT")
print(f"7. Different BankAccounts (Account 1 vs Account 2): Different hash? {fp8a != fp8b}")
