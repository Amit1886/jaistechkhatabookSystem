import sqlite3, json

conn = sqlite3.connect('db.sqlite3')
conn.row_factory = sqlite3.Row
cur = conn.cursor()

print("=== USERS 1 AND 2 IN accounts_user ===")
cur.execute("SELECT id, username, email, is_staff, is_superuser, is_active, date_joined FROM accounts_user WHERE id IN (1, 2);")
for r in cur.fetchall():
    print(dict(r))

print("\n=== USERPROFILES IN accounts_userprofile ===")
cur.execute("SELECT * FROM accounts_userprofile WHERE user_id IN (1, 2);")
for r in cur.fetchall():
    print(dict(r))

print("\n=== ERP BUSINESS MEMBERSHIPS ===")
cur.execute("SELECT * FROM jaistech_erp_userbusinessmembership WHERE user_id IN (1, 2);")
for r in cur.fetchall():
    print(dict(r))

print("\n=== RETAIL OS BRANCH USERS ===")
cur.execute("SELECT * FROM retail_os_branchuser WHERE user_id IN (1, 2);")
for r in cur.fetchall():
    print(dict(r))

print("\n=== USER GROUPS ===")
cur.execute("""
    SELECT aug.user_id, ag.id as group_id, ag.name 
    FROM accounts_user_groups aug 
    JOIN auth_group ag ON aug.group_id = ag.id 
    WHERE aug.user_id IN (1, 2);
""")
for r in cur.fetchall():
    print(dict(r))

print("\n=== USER DIRECT PERMISSIONS ===")
cur.execute("""
    SELECT aup.user_id, ap.id, ap.codename, ap.name 
    FROM accounts_user_user_permissions aup 
    JOIN auth_permission ap ON aup.permission_id = ap.id 
    WHERE aup.user_id IN (1, 2);
""")
for r in cur.fetchall():
    print(dict(r))
