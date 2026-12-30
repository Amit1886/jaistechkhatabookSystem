import sqlite3

conn = sqlite3.connect("db.sqlite3")
cur = conn.cursor()
cur.execute("PRAGMA table_info(accounts_user)")
existing = [r[1] for r in cur.fetchall()]

cols = [
    ("role", "varchar(40) DEFAULT ''"),
    ("parent_id", "bigint NULL REFERENCES accounts_user(id)"),
    ("referral_code", "varchar(24) NULL"),
    ("referred_by_id", "bigint NULL REFERENCES accounts_user(id)"),
    ("store_type", "varchar(12) DEFAULT 'hybrid'"),
    ("primary_role", "varchar(30) DEFAULT ''"),
    ("permissions_json", "text DEFAULT '{}'"),
    ("seller_id", "bigint NULL"),
    ("billing_access_level", "varchar(10) DEFAULT ''"),
    ("billing_role_type", "varchar(20) DEFAULT ''"),
    ("billing_child_role", "varchar(30) DEFAULT ''"),
]

for col_name, col_def in cols:
    if col_name not in existing:
        cur.execute(f"ALTER TABLE accounts_user ADD COLUMN {col_name} {col_def}")
        print("Added column", col_name)

conn.commit()
conn.close()
print("Repair completed.")
