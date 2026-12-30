import os
import sys
from pathlib import Path
from datetime import date

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.db import transaction
from core.services.transaction_360 import Transaction360Service
from commerce.models import Invoice, Order, Payment
from accounts.models import Expense
from ledger.models import LedgerTransaction
from bank_import.models import BankTransaction
from khataapp.models import Transaction as KhataTransaction, Party
from wallet.models import WalletTransaction, Wallet

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()
crm_user = User.objects.filter(username="crm360demo").first()

client_shadab = Client()
client_shadab.force_login(shadab)

client_crm = Client()
client_crm.force_login(crm_user)

client_anon = Client()

print("=" * 85)
print("BILLENTRA STEP 73.43: COMPLETE 9-RESOLVER TENANT ISOLATION & TEST DATA COMPLETION")
print("=" * 85)

results = []

# Wrap temporary test fixture creation in a transaction that will be rolled back!
with transaction.atomic():
    sid = transaction.savepoint()
    try:
        # 1. Payment
        shadab_inv = Invoice.objects.filter(order__owner=shadab).first()
        shadab_payment = Payment.objects.filter(invoice__order__owner=shadab).first()
        if not shadab_payment and shadab_inv:
            shadab_payment = Payment.objects.create(
                invoice=shadab_inv,
                amount=100.00,
                method="cash",
                reference="TEST-PAY-SHADAB-001"
            )

        crm_inv = Invoice.objects.filter(order__owner=crm_user).first()
        crm_payment = Payment.objects.filter(invoice__order__owner=crm_user).first()
        if not crm_payment and crm_inv:
            crm_payment = Payment.objects.create(
                invoice=crm_inv,
                amount=50.00,
                method="cash",
                reference="TEST-PAY-CRM-001"
            )

        # 2. KhataTransaction (created_by, date)
        shadab_party = Party.objects.filter(owner=shadab).first()
        shadab_khata = KhataTransaction.objects.filter(created_by=shadab).first()
        if not shadab_khata and shadab_party:
            shadab_khata = KhataTransaction.objects.create(
                created_by=shadab,
                party=shadab_party,
                amount=250.00,
                txn_type="gave",
                date=date.today(),
                notes="TEST-KHATA-SHADAB-001"
            )

        crm_party = Party.objects.filter(owner=crm_user).first()
        if not crm_party:
            crm_party = Party.objects.create(owner=crm_user, name="CRM Test Party", mobile="9876543210")
        crm_khata = KhataTransaction.objects.filter(created_by=crm_user).first()
        if not crm_khata and crm_party:
            crm_khata = KhataTransaction.objects.create(
                created_by=crm_user,
                party=crm_party,
                amount=150.00,
                txn_type="got",
                date=date.today(),
                notes="TEST-KHATA-CRM-001"
            )

        # 9 Resolvers definition
        resolvers_to_test = [
            ("invoice", Invoice.objects.filter(order__owner=shadab).first(), "Invoice"),
            ("order", Order.objects.filter(owner=shadab).first(), "Order"),
            ("payment", shadab_payment, "Payment"),
            ("expense", Expense.objects.filter(created_by=shadab).first(), "Expense"),
            ("bank_transaction", BankTransaction.objects.filter(account__connection__owner=shadab).first(), "BankTransaction"),
            ("ledger_transaction", LedgerTransaction.objects.filter(owner=shadab).first(), "LedgerTransaction"),
            ("khata_transaction", shadab_khata, "KhataTransaction"),
            ("party", Party.objects.filter(owner=shadab).first(), "Party"),
            ("wallet_transaction", WalletTransaction.objects.filter(wallet__user=shadab).first(), "WalletTransaction"),
        ]

        for entity_type, record, model_name in resolvers_to_test:
            if not record:
                results.append((f"{entity_type} ({model_name})", "No record available", "BLOCKED"))
                continue

            rec_id = record.id

            # 1. Tenant B accessing own record
            res_b = Transaction360Service.resolve_transaction_360(entity_type, rec_id, shadab)
            api_b = client_shadab.get(f"/api/transactions/{entity_type}/{rec_id}/source-explanation/")
            pass_b = res_b.get("found", False) and api_b.status_code == 200

            # 2. Tenant A attempting to access Tenant B record (Cross-tenant ID tampering)
            res_a = Transaction360Service.resolve_transaction_360(entity_type, rec_id, crm_user)
            api_a = client_crm.get(f"/api/transactions/{entity_type}/{rec_id}/source-explanation/")
            pass_a = (not res_a.get("found", False)) and api_a.status_code == 404

            # 3. Anonymous unauthenticated request
            api_anon = client_anon.get(f"/api/transactions/{entity_type}/{rec_id}/source-explanation/")
            pass_anon = api_anon.status_code in (302, 401, 403)

            # 4. Non-existent ID tampering (#999999)
            api_none = client_crm.get(f"/api/transactions/{entity_type}/999999/source-explanation/")
            pass_none = api_none.status_code == 404

            all_passed = pass_b and pass_a and pass_anon and pass_none
            detail_str = f"Own: {api_b.status_code} | Cross: {api_a.status_code} | Anon: {api_anon.status_code} | 999: {api_none.status_code}"
            results.append((f"{entity_type} ({model_name})", detail_str, "PASS" if all_passed else "FAIL"))

    finally:
        transaction.savepoint_rollback(sid)

print(f"{'RESOLVER':<35} | {'TEST DETAILS (Own|Cross|Anon|999)':<40} | {'VERDICT'}")
print("-" * 85)
for res_name, details, verdict in results:
    print(f"{res_name:<35} | {details:<40} | {verdict}")
print("=" * 85)
