import os
import shutil
import sqlite3
from datetime import datetime

DB_PATH = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3"
BACKUP_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\_appdata\backups"
os.makedirs(BACKUP_DIR, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup_path = os.path.join(BACKUP_DIR, f"db_step73_50_prestart_{timestamp}.sqlite3")

print("1. Creating Step 73.50 SQLite backup...")
shutil.copy2(DB_PATH, backup_path)
print(f"Backup created at: {backup_path}")
print(f"Primary DB size: {os.path.getsize(DB_PATH)} bytes")
print(f"Backup DB size: {os.path.getsize(backup_path)} bytes")

print("\n2. Checking integrity...")
for name, p in [("Primary", DB_PATH), ("Backup", backup_path)]:
    conn = sqlite3.connect(p)
    cur = conn.cursor()
    res = cur.execute("PRAGMA integrity_check;").fetchone()[0]
    print(f"{name} integrity check: {res}")
    conn.close()

print("\n3. Capturing baseline row counts & control totals...")
conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

queries = {
    "bank_transactions": "SELECT COUNT(*) FROM bank_import_banktransaction",
    "bank_accounts": "SELECT COUNT(*) FROM bank_import_bankaccount",
    "bank_connections": "SELECT COUNT(*) FROM bank_import_bankconnection",
    "ledger_transactions": "SELECT COUNT(*) FROM ledger_ledgertransaction",
    "ledger_entries": "SELECT COUNT(*) FROM ledger_ledgerentry",
    "journal_vouchers": "SELECT COUNT(*) FROM ledger_journalvoucher",
    "journal_voucher_lines": "SELECT COUNT(*) FROM ledger_journalvoucherline",
    "invoices": "SELECT COUNT(*) FROM commerce_invoice",
    "orders": "SELECT COUNT(*) FROM commerce_order",
    "payments": "SELECT COUNT(*) FROM commerce_payment",
    "expenses": "SELECT COUNT(*) FROM accounts_expense",
    "wallets": "SELECT COUNT(*) FROM wallet_wallet",
    "wallet_transactions": "SELECT COUNT(*) FROM wallet_wallettransaction",
    "realtime_events": "SELECT COUNT(*) FROM realtime_realtimeevent",
}

for k, q in queries.items():
    try:
        cnt = cur.execute(q).fetchone()[0]
        print(f"  {k}: {cnt}")
    except Exception as e:
        print(f"  {k}: ERROR ({e})")

print("\n4. Checking invariant records:")
bt1 = cur.execute("SELECT id, reconciliation_status, account_id, amount, reference_number FROM bank_import_banktransaction WHERE id = 1").fetchone()
bt24 = cur.execute("SELECT id, reconciliation_status, account_id, amount, reference_number FROM bank_import_banktransaction WHERE id = 24").fetchone()
bt27 = cur.execute("SELECT id, reconciliation_status, account_id, amount, reference_number FROM bank_import_banktransaction WHERE id = 27").fetchone()
print("  BT #1:", bt1)
print("  BT #24:", bt24)
print("  BT #27:", bt27)

v405 = cur.execute("SELECT id, voucher_type, reference_no, total_debit, total_credit, owner_id FROM ledger_ledgertransaction WHERE id = 405").fetchone()
v406 = cur.execute("SELECT id, voucher_type, reference_no, total_debit, total_credit, owner_id FROM ledger_ledgertransaction WHERE id = 406").fetchone()
print("  Voucher #405 (LedgerTransaction):", v405)
print("  Voucher #406 (LedgerTransaction):", v406)

entries_1031_1034 = cur.execute("SELECT id, transaction_id, account_id, debit, credit FROM ledger_ledgerentry WHERE id IN (1031, 1032, 1033, 1034)").fetchall()
print("  Entries #1031-#1034 count:", len(entries_1031_1034))
for e in entries_1031_1034:
    print("   ", e)

w1 = cur.execute("SELECT id, balance, balance_paise FROM wallet_wallet WHERE id = 1").fetchone()
print("  Wallet #1 balance:", w1)

conn.close()
print("\nStep 73.50 Safety baseline check complete!")
