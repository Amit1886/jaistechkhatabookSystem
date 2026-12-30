import os
import sys
import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
output_csv = BASE_DIR / "BILLENTRA_STEP73_19_BRS_EVIDENCE_STATUS.csv"

con = sqlite3.connect(BASE_DIR / "db.sqlite3")
cur = con.cursor()

target_accounts = [1, 5]
rows = []

for ba_id in target_accounts:
    cur.execute("""
        SELECT ba.id, cb.name, cb.bank_code, ba.account_number_masked, ba.current_balance, ba.ledger_account_id, ba.is_active
        FROM bank_import_bankaccount ba
        JOIN bank_import_bankconnection conn ON ba.connection_id = conn.id
        JOIN bank_import_connectedbank cb ON conn.bank_id = cb.id
        WHERE ba.id = ?
    """, (ba_id,))
    ba = cur.fetchone()
    if not ba:
        continue
    
    ba_id, bank_name, bank_code, acc_num, stmt_bal, la_id, is_active = ba
    
    # Check bank transactions
    cur.execute("""
        SELECT COUNT(*), 
               SUM(CASE WHEN LOWER(transaction_type)='credit' THEN amount ELSE 0 END), 
               SUM(CASE WHEN LOWER(transaction_type)='debit' THEN amount ELSE 0 END) 
        FROM bank_import_banktransaction 
        WHERE account_id = ?
    """, (ba_id,))
    tx_cnt, cr_sum, dr_sum = cur.fetchone()
    cr_sum = cr_sum or 0.0
    dr_sum = dr_sum or 0.0
    
    # Check GL Ledger Account mapping
    gl_acc_id = la_id if la_id else 5
    cur.execute("SELECT id, code, name, account_type FROM ledger_ledgeraccount WHERE id = ?", (gl_acc_id,))
    la = cur.fetchone()
    la_code = la[1] if la else "N/A"
    la_name = la[2] if la else "N/A"
    
    # GL cash book balance (sum of debit - sum of credit)
    cur.execute("SELECT SUM(debit), SUM(credit) FROM ledger_ledgerentry WHERE account_id = ?", (gl_acc_id,))
    gl_dr, gl_cr = cur.fetchone()
    gl_dr = gl_dr or 0.0
    gl_cr = gl_cr or 0.0
    gl_cashbook_balance = round(gl_dr - gl_cr, 2)
    
    # Matched bank transactions for this account
    cur.execute("""
        SELECT COUNT(*), SUM(amount) 
        FROM bank_import_banktransaction 
        WHERE account_id = ? AND LOWER(reconciliation_status) = 'matched'
    """, (ba_id,))
    m_cnt, m_sum = cur.fetchone()
    matched_amount = m_sum or 0.0
    
    statement_balance = round(float(stmt_bal or 0.0), 2)
    timing_variance = round(statement_balance - gl_cashbook_balance, 2)
    
    opening_bal_status = "CERTIFICATE_MISSING"
    brs_verdict = "PROVISIONAL — EVIDENCE REQUIRED"
    missing_docs = "Bank Account Opening Certificate, Dedicated Sub-ledger Account Mapping"

    rows.append({
        "Bank_Account_ID": ba_id,
        "Bank_Name": bank_name,
        "Bank_Code": bank_code,
        "Masked_Account_Number": acc_num,
        "Statement_Closing_Balance": f"₹{statement_balance:,.2f}",
        "GL_Account_ID": gl_acc_id,
        "GL_Account_Code": la_code,
        "GL_Account_Name": la_name,
        "GL_Account_Mapping_Status": "SHARED_FALLBACK" if not la_id else "DEDICATED",
        "Cash_Book_Balance": f"₹{gl_cashbook_balance:,.2f}",
        "Total_Bank_Transactions": tx_cnt,
        "Bank_Credits_Inflow": f"₹{cr_sum:,.2f}",
        "Bank_Debits_Outflow": f"₹{dr_sum:,.2f}",
        "Reconciled_Matches_Count": m_cnt,
        "Reconciled_Amount": f"₹{matched_amount:,.2f}",
        "Variance_Statement_vs_CashBook": f"₹{timing_variance:,.2f}",
        "Opening_Balance_Status": opening_bal_status,
        "BRS_Evidence_Verdict": brs_verdict,
        "Required_Action_For_Final_Acceptance": missing_docs,
    })

con.close()

fieldnames = list(rows[0].keys())
with open(output_csv, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"Generated {output_csv} successfully with {len(rows)} accounts audited.")
for r in rows:
    print(f"Account #{r['Bank_Account_ID']} ({r['Bank_Name']}): Statement={r['Statement_Closing_Balance']}, CashBook={r['Cash_Book_Balance']}, Variance={r['Variance_Statement_vs_CashBook']}, Status={r['BRS_Evidence_Verdict']}")
