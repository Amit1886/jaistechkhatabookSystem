import sqlite3
con = sqlite3.connect('_appdata/Billentra/db.sqlite3')
cur = con.cursor()
print('=== RoleTemplates ===')
cur.execute("SELECT id, key, label, is_active FROM saas_roletemplate ORDER BY key")
for r in cur.fetchall():
    print('  ', r)
print('=== RoleTemplatePermissions ===')
cur.execute("""
    SELECT rt.key as role, pn.key as perm, rtp.effect
    FROM saas_roletemplatepermission rtp
    JOIN saas_roletemplate rt ON rtp.role_id = rt.id
    JOIN saas_permissionnode pn ON rtp.permission_id = pn.id
    ORDER BY rt.key, pn.key
""")
for r in cur.fetchall():
    print('  ', r)