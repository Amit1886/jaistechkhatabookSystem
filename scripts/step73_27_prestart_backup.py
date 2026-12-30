import os
import sys
import datetime
import shutil
import sqlite3
import django

# Setup django
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.conf import settings
from commerce.models import Invoice, Payment
from wallet.models import Wallet, WalletTransaction
from ledger.models import LedgerEntry
from bank_import.models import BankConnection, BankTransaction

# 1. Take Backup
db_path = settings.DATABASES['default']['NAME']
now_str = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
backup_dir = os.path.join(settings.BASE_DIR, '_appdata', 'backups')
os.makedirs(backup_dir, exist_ok=True)
backup_file = os.path.join(backup_dir, f'db_step73_27_prestart_{now_str}.sqlite3')
shutil.copy2(db_path, backup_file)

# 2. Check Backup Integrity
conn = sqlite3.connect(backup_file)
cur = conn.cursor()
cur.execute('PRAGMA integrity_check')
res = cur.fetchone()[0]
conn.close()

print(f"BACKUP_FILE: {backup_file}")
print(f"INTEGRITY: {res}")
print(f"DB_PATH: {db_path}")

# 3. Print baseline numbers from Django ORM and raw sqlite
con = sqlite3.connect(db_path)
c = con.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%invoice%'")
print("Invoice tables in sqlite:", c.fetchall())

print(f"ORM Invoices count: {Invoice.objects.count()}")
print(f"ORM Payments count: {Payment.objects.count()}")
print(f"ORM Wallets count: {Wallet.objects.count()}")
print(f"ORM WalletTxns count: {WalletTransaction.objects.count()}")
print(f"ORM BankConns count: {BankConnection.objects.count()}")
print(f"ORM BankTxns count: {BankTransaction.objects.count()}")

con.close()
