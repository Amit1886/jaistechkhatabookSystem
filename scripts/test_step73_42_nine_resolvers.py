import os
import sys
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from core.services.transaction_360 import Transaction360Service
from commerce.models import Invoice, Order, Payment
from accounts.models import Expense
from ledger.models import LedgerTransaction
from bank_import.models import BankTransaction
from khataapp.models import Transaction as KhataTransaction, Party
from wallet.models import WalletTransaction

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()
crm_user = User.objects.filter(username="crm360demo").first()

client_shadab = Client()
client_shadab.force_login(shadab)

client_crm = Client()
client_crm.force_login(crm_user)

client_anon = Client()

print("=" * 80)
print("STEP 73.42: TRANSACTION360 NINE-RESOLVER TENANT ISOLATION SUITE")
print("=" * 80)

# The 9 entity types supported by Transaction360Service
resolvers = [
    ("invoice", Invoice, "order__owner"),
    ("order", Order, "owner"),
    ("payment", Payment, "order__owner"),
    ("expense", Expense, "created_by"),
    ("bank_transaction", BankTransaction, "account__connection__owner"),
    ("ledger_transaction", LedgerTransaction, "owner"),
    ("khata_transaction", KhataTransaction, "user"),
    ("party", Party, "owner"),
    ("wallet_transaction", WalletTransaction, "wallet__user"),
]

results = []

for entity_type, model_cls, owner_field in resolvers:
    # 1. Find record owned by shadab (Tenant B)
    shadab_rec = None
    crm_rec = None
    
    try:
        if owner_field == "order__owner":
            shadab_rec = model_cls.objects.filter(order__owner=shadab).first()
            crm_rec = model_cls.objects.filter(order__owner=crm_user).first()
        elif owner_field == "account__connection__owner":
            shadab_rec = model_cls.objects.filter(account__connection__owner=shadab).first()
            crm_rec = model_cls.objects.filter(account__connection__owner=crm_user).first()
        elif owner_field == "wallet__user":
            shadab_rec = model_cls.objects.filter(wallet__user=shadab).first()
            crm_rec = model_cls.objects.filter(wallet__user=crm_user).first()
        else:
            shadab_rec = model_cls.objects.filter(**{owner_field: shadab}).first()
            crm_rec = model_cls.objects.filter(**{owner_field: crm_user}).first()
    except Exception as e:
        pass

    print(f"\n--- Testing Resolver: [{entity_type.upper()}] ---")
    print(f"  Tenant B (Shadab) record: #{shadab_rec.id if shadab_rec else 'None'}")
    print(f"  Tenant A (CRM) record:    #{crm_rec.id if crm_rec else 'None'}")

    # Test 1: Tenant B accessing own record
    if shadab_rec:
        res_own = Transaction360Service.resolve_transaction_360(entity_type, shadab_rec.id, shadab)
        api_own = client_shadab.get(f"/api/transactions/{entity_type}/{shadab_rec.id}/source-explanation/")
        pass_own = res_own.get("found", False) and api_own.status_code == 200
        results.append((f"{entity_type}: Tenant B accessing own record", "200/found=True" if pass_own else f"res={res_own.get('found')}, api={api_own.status_code}", "PASS" if pass_own else "FAIL"))
    else:
        results.append((f"{entity_type}: Tenant B accessing own record", "No test record", "PARTIAL"))

    # Test 2: Tenant A attempting cross-tenant access to Tenant B record (Tampering)
    if shadab_rec:
        res_cross = Transaction360Service.resolve_transaction_360(entity_type, shadab_rec.id, crm_user)
        api_cross = client_crm.get(f"/api/transactions/{entity_type}/{shadab_rec.id}/source-explanation/")
        pass_cross = (not res_cross.get("found", False)) and (api_cross.status_code == 404)
        results.append((f"{entity_type}: Tenant A accessing Tenant B record (Tampering)", "404/found=False" if pass_cross else f"res={res_cross.get('found')}, api={api_cross.status_code}", "PASS" if pass_cross else "FAIL"))
    else:
        results.append((f"{entity_type}: Cross-tenant tampering", "No test record", "PARTIAL"))

    # Test 3: Unauthenticated access to Source Explanation API
    if shadab_rec:
        api_anon = client_anon.get(f"/api/transactions/{entity_type}/{shadab_rec.id}/source-explanation/")
        pass_anon = api_anon.status_code in (302, 401, 403)
        results.append((f"{entity_type}: Unauthenticated API request", str(api_anon.status_code), "PASS" if pass_anon else "FAIL"))

    # Test 4: Non-existent record ID
    api_nonexist = client_crm.get(f"/api/transactions/{entity_type}/999999/source-explanation/")
    pass_nonexist = api_nonexist.status_code == 404
    results.append((f"{entity_type}: Non-existent record ID #999999", str(api_nonexist.status_code), "PASS" if pass_nonexist else "FAIL"))

print("\n" + "=" * 80)
print(f"{'TEST DESCRIPTION':<55} | {'ACTUAL':<20} | {'VERDICT'}")
print("-" * 80)
for desc, actual, verdict in results:
    print(f"{desc:<55} | {actual:<20} | {verdict}")
print("=" * 80)
