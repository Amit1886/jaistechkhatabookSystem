import sqlite3, json

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== 1. VOUCHERS 405 AND 406 DETAILED PROFILE ===")
cur.execute('''
SELECT t.id, t.voucher_type, t.date, t.reference_type, t.reference_id, t.reference_no, t.narration,
       t.total_debit, t.total_credit, t.created_at, t.owner_id,
       u.username, u.email, u.is_superuser, u.is_staff
FROM ledger_ledgertransaction t
LEFT JOIN accounts_user u ON t.owner_id = u.id
WHERE t.id IN (405, 406);
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 2. USERS 1 AND 2 PROFILE & COMPANY/BRANCH/TENANT ===")
cur.execute('''
SELECT u.id, u.username, u.email, u.is_superuser, u.is_staff, u.is_active, u.date_joined
FROM accounts_user u
WHERE u.id IN (1, 2);
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== USER MEMBERSHIPS & BUSINESSES ===")
for tbl in ['jaistech_erp_userbusinessmembership', 'accounts_userprofile', 'core_settings_companysettings']:
    try:
        cur.execute(f"SELECT * FROM {tbl} WHERE user_id IN (1, 2);")
        for row in cur.fetchall():
            print(f"  {tbl}: {dict(row)}")
    except Exception as e:
        try:
            cur.execute(f"SELECT * FROM {tbl} LIMIT 5;")
            for row in cur.fetchall():
                print(f"  {tbl} (sample): {dict(row)}")
        except Exception as e2:
            print(f"  {tbl} error: {e2}")

print("\n=== 3. BANK TRANSACTION 24 & BANK ACCOUNT 5 OWNERSHIP ===")
cur.execute('''
SELECT bt.id as bt_id, bt.account_id, bt.amount, bt.transaction_type, bt.reference_number, bt.reconciliation_status,
       ba.id as ba_id, ba.account_holder_name, ba.account_number_masked, ba.connection_id,
       bc.owner_id as conn_owner_id, u.username as conn_owner_name, bc.company_id, bc.branch_id,
       cbank.name as bank_name
FROM bank_import_banktransaction bt
JOIN bank_import_bankaccount ba ON bt.account_id = ba.id
JOIN bank_import_bankconnection bc ON ba.connection_id = bc.id
JOIN accounts_user u ON bc.owner_id = u.id
JOIN bank_import_connectedbank cbank ON bc.bank_id = cbank.id
WHERE bt.id = 24;
''')
for r in cur.fetchall():
    print(dict(r))

print("\n=== 4. CORRECTION TICKET AND AUDIT RECORDS FOR TICKET CORR-BT24-VCH405-20261118105005 ===")
cur.execute('''
SELECT raw_payload FROM bank_import_banktransaction WHERE id = 24;
''')
raw = json.loads(cur.fetchone()[0])
corr = raw.get('gl_correction_request', {})
print("Correction Request Summary:")
for k, v in corr.items():
    if k != 'history':
        print(f"  {k}: {v}")
print("Correction History Log:")
for h in corr.get('history', []):
    print(f"  {h}")

conn.close()
