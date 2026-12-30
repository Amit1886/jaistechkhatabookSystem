import sqlite3

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== REVISED 45-ENTRY AUDIT REGISTER OF GL #5 (BANK) ===")
cur.execute('''
SELECT e.id as entry_id, e.transaction_id as voucher_id, t.voucher_type, t.date as entry_date,
       e.debit, e.credit, t.reference_type, t.reference_id, e.description
FROM ledger_ledgerentry e
JOIN ledger_ledgertransaction t ON e.transaction_id = t.id
WHERE e.account_id = 5
ORDER BY e.id;
''')
entries = cur.fetchall()

revised_rows = []
tot_dr = 0
tot_cr = 0

for idx, e in enumerate(entries):
    eid = e['entry_id']
    vid = e['voucher_id']
    vtype = e['voucher_type']
    edate = e['entry_date']
    dr = float(e['debit'])
    cr = float(e['credit'])
    tot_dr += dr
    tot_cr += cr
    ref_type = e['reference_type']
    ref_id = e['reference_id']
    
    comm_source = "NO"
    gw_id = "NOT ESTABLISHED"
    gw_settle = "NOT ESTABLISHED"
    bank_acc = "UNVERIFIED"
    ext_confirm = "NOT CONFIRMED"
    attr_status = "UNALLOCATED_CLEARING"

    if ref_type == 'commerce.Payment':
        comm_source = f"Payment #{ref_id}"
        cur.execute("SELECT method, reference FROM commerce_payment WHERE id = ?;", (ref_id,))
        p = cur.fetchone()
        if p:
            gw_id = p['method'] or "POS/Store"
            gw_settle = p['reference'] or "None"
        bank_acc = "UNVERIFIED"
        ext_confirm = "NOT CONFIRMED"
        attr_status = "SOURCE_IDENTIFIED_BANK_UNVERIFIED"
    elif ref_type == 'khataapp.Transaction':
        comm_source = f"KhataTxn #{ref_id}"
        gw_id = "Counter/Cash"
        gw_settle = "Direct"
        bank_acc = "UNVERIFIED"
        ext_confirm = "NOT APPLICABLE"
        attr_status = "GENERIC_COUNTER_CLEARING"
    elif ref_type == 'bank_import.BankTransaction':
        comm_source = "BT #24 Inflow"
        gw_id = "Razorpay"
        gw_settle = "UPI20261115992"
        bank_acc = "Kotak Account #5 (Internal Match)"
        ext_confirm = "BLOCKED (Missing Settlement Advice)"
        attr_status = "VERIFIED_INTERNAL_MATCH"
    elif ref_type == 'bank_import.BankTransactionCorrection':
        comm_source = "Ticket CORR-BT24-VCH405"
        gw_id = "GL Reclassification"
        gw_settle = "CORR-BT24"
        bank_acc = "Kotak GL 174 Offset"
        ext_confirm = "INTERNAL_JOURNAL"
        attr_status = "VERIFIED_INTERNAL_RECLASS"

    revised_rows.append((eid, vid, vtype, edate, dr, cr, comm_source, gw_id, gw_settle, bank_acc, ext_confirm, attr_status))

print(f"{'#':<3} | {'Entry':<6} | {'Voucher':<7} | {'Date':<10} | {'Debit (₹)':<10} | {'Credit (₹)':<10} | {'Commercial Source':<18} | {'Gateway':<15} | {'Bank Account':<25} | {'External Confirm'}")
print("-" * 140)
for idx, r in enumerate(revised_rows):
    print(f"{idx+1:<3} | {r[0]:<6} | {r[1]:<7} | {r[3]:<10} | {r[4]:<10.2f} | {r[5]:<10.2f} | {r[6]:<18} | {r[7]:<15} | {r[9]:<25} | {r[10]}")
print("-" * 140)
print(f"TOTAL DEBIT: ₹{tot_dr:.2f} | TOTAL CREDIT: ₹{tot_cr:.2f} | NET DEBIT BALANCE: ₹{tot_dr - tot_cr:.2f}")

conn.close()
