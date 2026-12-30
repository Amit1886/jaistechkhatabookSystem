import os
import sys
import sqlite3
import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.conf import settings

con = sqlite3.connect(settings.DATABASES['default']['NAME'])
cur = con.cursor()
cur.execute('SELECT COUNT(*), SUM(amount) FROM commerce_invoice')
print('Invoices:', cur.fetchone())
cur.execute('SELECT COUNT(*), SUM(amount) FROM commerce_payment')
print('Payments:', cur.fetchone())
cur.execute('SELECT COUNT(*) FROM wallet_wallet')
print('Wallets:', cur.fetchone()[0])
cur.execute('SELECT COUNT(*) FROM wallet_wallettransaction')
print('WalletTxns:', cur.fetchone()[0])
cur.execute("SELECT balance FROM wallet_wallet WHERE user_id = (SELECT id FROM accounts_user WHERE username='Shadab')")
print('Shadab balance:', cur.fetchone()[0])
cur.execute('SELECT SUM(debit), SUM(credit) FROM ledger_ledgerentry')
print('Ledger dr/cr:', cur.fetchone())
cur.execute('SELECT COUNT(*) FROM bank_import_bankconnection')
print('BankConns:', cur.fetchone()[0])
cur.execute('SELECT COUNT(*) FROM bank_import_banktransaction')
print('BankTxns:', cur.fetchone()[0])
con.close()
