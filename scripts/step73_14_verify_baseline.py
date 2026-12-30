import sqlite3
import sys

con = sqlite3.connect("db.sqlite3")
cur = con.cursor()
cur.execute("PRAGMA integrity_check")
row = cur.fetchone()
print(f"INTEGRITY: {row[0]}")

cur.execute("SELECT COUNT(*), SUM(amount) FROM commerce_invoice")
inv = cur.fetchone()
print(f"INVOICES: count={inv[0]}, sum={inv[1]}")

cur.execute("SELECT COUNT(*), SUM(amount) FROM commerce_payment")
pay = cur.fetchone()
print(f"PAYMENTS: count={pay[0]}, sum={pay[1]}")

cur.execute("SELECT COUNT(*) FROM wallet_wallet")
w_cnt = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM wallet_wallettransaction")
wt_cnt = cur.fetchone()[0]
cur.execute("SELECT balance FROM wallet_wallet WHERE user_id = (SELECT id FROM accounts_user WHERE username='Shadab')")
w_bal = cur.fetchone()
print(f"WALLETS: count={w_cnt}, txns={wt_cnt}, shadab_balance={w_bal[0] if w_bal else None}")

cur.execute("SELECT SUM(debit), SUM(credit) FROM ledger_ledgerentry")
led = cur.fetchone()
print(f"LEDGER: debit={led[0]}, credit={led[1]}")

cur.execute("SELECT COUNT(*) FROM bank_import_bankconnection")
bc_cnt = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM bank_import_banktransaction")
bt_cnt = cur.fetchone()[0]
print(f"BANK: connections={bc_cnt}, transactions={bt_cnt}")

con.close()
