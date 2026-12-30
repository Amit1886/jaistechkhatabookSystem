"""
Comprehensive leads_lead schema alignment.
Compares model fields vs actual DB columns and adds all missing ones.
"""
import os, sys

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.db import connection

cursor = connection.cursor()
cursor.execute("PRAGMA table_info(leads_lead)")
rows = cursor.fetchall()
existing_cols = {row[1] for row in rows}
print("Existing columns:", sorted(existing_cols))

from leads.models import Lead

# Map field -> SQL type
type_map = {
    'BigAutoField': 'INTEGER',
    'AutoField': 'INTEGER',
    'CharField': 'varchar(255)',
    'TextField': 'TEXT',
    'EmailField': 'varchar(254)',
    'URLField': 'varchar(200)',
    'IntegerField': 'INTEGER',
    'BigIntegerField': 'bigint',
    'PositiveIntegerField': 'INTEGER',
    'PositiveSmallIntegerField': 'smallint',
    'BooleanField': 'bool',
    'DateTimeField': 'datetime',
    'DateField': 'date',
    'FloatField': 'real',
    'DecimalField': 'decimal',
    'JSONField': 'TEXT',
    'ForeignKey': 'bigint',
}

alters = []
for field in Lead._meta.get_fields():
    if not hasattr(field, 'column'):
        continue
    col = field.column
    if col in existing_cols:
        continue
    if col == 'id':
        continue
    
    fname = field.__class__.__name__
    sql_type = type_map.get(fname, 'TEXT')
    
    # For ForeignKey, use NULL and reference
    if fname == 'ForeignKey':
        related_model = field.related_model
        if related_model:
            db_table = related_model._meta.db_table
            sql = f"ALTER TABLE leads_lead ADD COLUMN {col} bigint NULL REFERENCES {db_table}(id) DEFERRABLE INITIALLY DEFERRED"
        else:
            sql = f"ALTER TABLE leads_lead ADD COLUMN {col} bigint NULL"
    elif fname == 'BooleanField':
        default = '0' if not field.default else ('1' if field.default else '0')
        sql = f"ALTER TABLE leads_lead ADD COLUMN {col} bool NOT NULL DEFAULT {default}"
    elif fname in ('CharField', 'TextField', 'EmailField', 'URLField') and not field.null:
        sql = f"ALTER TABLE leads_lead ADD COLUMN {col} TEXT NOT NULL DEFAULT ''"
    elif fname == 'PositiveIntegerField' and not field.null:
        sql = f"ALTER TABLE leads_lead ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0"
    elif fname == 'PositiveSmallIntegerField' and not field.null:
        sql = f"ALTER TABLE leads_lead ADD COLUMN {col} smallint NOT NULL DEFAULT 0"
    elif fname == 'JSONField' and not field.null:
        sql = f"ALTER TABLE leads_lead ADD COLUMN {col} TEXT NOT NULL DEFAULT 'null'"
    else:
        sql = f"ALTER TABLE leads_lead ADD COLUMN {col} {sql_type} NULL"
    
    alters.append((col, sql))

if not alters:
    print("\n[OK] No missing columns!")
else:
    print(f"\n[ADDING] {len(alters)} missing columns:")
    for col, sql in alters:
        print(f"  {col}")
        try:
            cursor.execute(sql)
            connection.commit()
            print(f"    -> OK")
        except Exception as e:
            print(f"    -> ERROR: {e}")

# Final check
cursor.execute("PRAGMA table_info(leads_lead)")
final = [r[1] for r in cursor.fetchall()]
print(f"\nFinal column count: {len(final)}")
print("All columns:", final)

