import sqlite3, json, hashlib, os

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== 1. VOUCHER 405 AND 406 FIELD-LEVEL OWNERSHIP MATRIX ===")
cur.execute('''
SELECT t.id as voucher_id, t.voucher_type, t.date, t.reference_type, t.reference_id, t.reference_no,
       t.owner_id as posting_actor_id, u.username as posting_actor_username,
       p.company_id as tenant_company_id, cs.company_name,
       t.total_debit, t.total_credit, t.narration, t.created_at
FROM ledger_ledgertransaction t
LEFT JOIN accounts_user u ON t.owner_id = u.id
LEFT JOIN accounts_userprofile p ON u.id = p.user_id
LEFT JOIN core_settings_companysettings cs ON p.company_id = cs.id
WHERE t.id IN (405, 406);
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 2. BT #24 & TICKET AUDIT DETAIL ===")
cur.execute('''
SELECT bt.id, bt.account_id, ba.connection_id, bc.owner_id as conn_owner_id,
       bc.company_id as conn_company_id, bc.branch_id as conn_branch_id,
       bt.raw_payload
FROM bank_import_banktransaction bt
JOIN bank_import_bankaccount ba ON bt.account_id = ba.id
JOIN bank_import_bankconnection bc ON ba.connection_id = bc.id
WHERE bt.id = 24;
''')
r = cur.fetchone()
if r:
    d = dict(r)
    print("BT ID:", d['id'], "Account:", d['account_id'], "Conn Owner:", d['conn_owner_id'], "Conn Company:", d['conn_company_id'])
    raw = json.loads(d['raw_payload'])
    corr = raw.get('gl_correction_request', {})
    print("Ticket Reference:", corr.get('ticket_reference'))
    print("Maker:", corr.get('requested_by_username'), "ID:", corr.get('requested_by_id'))
    print("Checker:", corr.get('approved_by_username'), "ID:", corr.get('approved_by_id'))
    print("Approval Notes:", corr.get('approval_notes'))
    print("History:")
    for h in corr.get('history', []):
        print(" ", h)

print("\n=== 3. BT #1, BT #24, BT #27 SOURCE FILE & BATCH INVESTIGATION ===")
# Check where statement files live
for root, dirs, files in os.walk('media'):
    for file in files:
        if 'consolidated' in file or 'Transactions' in file or 'test_statement' in file:
            full_p = os.path.join(root, file)
            with open(full_p, 'rb') as f:
                content = f.read()
                h = hashlib.sha256(content).hexdigest()
            print(f"File: {full_p} | Size: {len(content)} bytes | SHA256: {h}")
            # check if UPI20261115992 in content
            if b'UPI20261115992' in content:
                print(f"  --> MATCH FOUND: 'UPI20261115992' in {full_p}!")
                lines = content.decode('utf-8', errors='ignore').splitlines()
                for idx, line in enumerate(lines):
                    if 'UPI20261115992' in line:
                        print(f"      Row {idx+1}: {line}")

print("\n=== 4. BT #1 AND BT #24 RAW PAYLOADS & IMPORT SOURCES ===")
cur.execute("SELECT id, account_id, provider_transaction_id, reference_number, raw_payload, created_at FROM bank_import_banktransaction WHERE id IN (1, 24);")
for r in cur.fetchall():
    d = dict(r)
    print(f"BT #{d['id']}: account={d['account_id']}, prov_id={d['provider_transaction_id']}, ref={d['reference_number']}, created={d['created_at']}")
    print(f"   raw_payload: {d['raw_payload']}")

conn.close()
