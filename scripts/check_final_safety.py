import sqlite3

con = sqlite3.connect(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3")
cur = con.cursor()
print("integrity:", cur.execute("PRAGMA integrity_check;").fetchone()[0])
print("vouchers_405_406_lines:", cur.execute("SELECT COUNT(id) FROM ledger_journalvoucherline WHERE voucher_id IN (405, 406)").fetchone()[0])
print("ledger_entries_1031_1034:", cur.execute("SELECT COUNT(id) FROM ledger_ledgerentry WHERE id IN (1031, 1032, 1033, 1034)").fetchone()[0])
print("bt1:", cur.execute("SELECT id, reconciliation_status, account_id, reference_number FROM bank_import_banktransaction WHERE id = 1").fetchone())
print("bt24:", cur.execute("SELECT id, reconciliation_status, account_id, reference_number FROM bank_import_banktransaction WHERE id = 24").fetchone())
print("bt27:", cur.execute("SELECT id, reconciliation_status, account_id, reference_number FROM bank_import_banktransaction WHERE id = 27").fetchone())
print("idfc_defect_count:", cur.execute("SELECT COUNT(id) FROM bank_import_banktransaction WHERE description LIKE '%IDFC%'").fetchone()[0])
con.close()
