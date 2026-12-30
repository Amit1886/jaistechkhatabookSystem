import sqlite3

paths = [
    '_appdata/Billentra/db.sqlite3',
    '_appdata/backups/db_step73_31_prestart_20261118_131354.sqlite3',
]

for p in paths:
    con = sqlite3.connect(p)
    cur = con.cursor()
    cur.execute('SELECT COUNT(*) FROM bank_import_banktransaction')
    bt = cur.fetchone()[0]
    cur.execute('SELECT COUNT(*) FROM ledger_ledgertransaction')
    lt = cur.fetchone()[0]
    cur.execute('SELECT SUM(debit), SUM(credit) FROM ledger_ledgerentry')
    dr_cr = cur.fetchone()
    cur.execute('SELECT COUNT(*) FROM commerce_invoice')
    inv = cur.fetchone()[0]
    cur.execute('SELECT COUNT(*) FROM commerce_payment')
    pay = cur.fetchone()[0]
    print(f"Path: {p}")
    print(f"  BankTxns: {bt}")
    print(f"  LedgerTxns: {lt}")
    print(f"  Dr/Cr: {dr_cr}")
    print(f"  Invoices: {inv}")
    print(f"  Payments: {pay}")
    con.close()
