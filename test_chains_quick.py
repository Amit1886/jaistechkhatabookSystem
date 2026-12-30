import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from django.contrib.auth import get_user_model
from core.services.transaction_360 import Transaction360Service

User = get_user_model()
shadab = User.objects.get(username="Shadab")

print("--- TESTING BT 24 RESOLUTION ---")
res_bt = Transaction360Service.resolve_transaction_360("bank_transaction", 24, shadab)
for node in res_bt["interactive_chain"]:
    print(f"  [{node['step']}] -> {node['label']} | status: {node['status']} | url: {node['url']}")

print("\n--- TESTING INVOICE 3 RESOLUTION ---")
res_inv = Transaction360Service.resolve_transaction_360("invoice", 3, shadab)
for node in res_inv["interactive_chain"]:
    print(f"  [{node['step']}] -> {node['label']} | status: {node['status']} | url: {node['url']}")

print("\n--- TESTING EXPENSE 14 RESOLUTION ---")
res_exp = Transaction360Service.resolve_transaction_360("expense", 14, shadab)
for node in res_exp["interactive_chain"]:
    print(f"  [{node['step']}] -> {node['label']} | status: {node['status']} | url: {node['url']}")

print("\n--- TESTING WALLET TXN 546 RESOLUTION ---")
res_wt = Transaction360Service.resolve_transaction_360("wallet_transaction", 546, shadab)
for node in res_wt["interactive_chain"]:
    print(f"  [{node['step']}] -> {node['label']} | status: {node['status']} | url: {node['url']}")
