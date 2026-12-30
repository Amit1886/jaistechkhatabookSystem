import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from django.apps import apps
from django.conf import settings

print("=" * 80)
print("PHASE 0: COMPREHENSIVE ARCHITECTURAL AUDIT OF JAISTECH ERP")
print("=" * 80)
print("DJANGO VERSION:", django.get_version())
print("PYTHON VERSION:", sys.version)

installed_apps = [app.name for app in apps.get_app_configs()]
print(f"\nTOTAL INSTALLED APPS ({len(installed_apps)}):")
for a in sorted(installed_apps):
    print("  -", a)

print("\n" * 2)
print("=" * 80)
print("SEARCHING FOR RELEVANT EXISTING MODELS & FUNCTIONALITY")
print("=" * 80)

# Check Commerce Models (Products, Invoices, Payments, Orders, Vouchers, Units, Warehouses)
print("\n[1] COMMERCE MODELS:")
for m in apps.get_app_config("commerce").get_models():
    print(f"  - commerce.{m.__name__} (Table: {m._meta.db_table})")

# Check Khataapp Models (Parties, Customer, Supplier)
if apps.is_installed("khataapp"):
    print("\n[2] KHATAAPP MODELS:")
    for m in apps.get_app_config("khataapp").get_models():
        print(f"  - khataapp.{m.__name__} (Table: {m._meta.db_table})")

# Check Ledger Models (Accounting, Transactions, Entries)
if apps.is_installed("ledger"):
    print("\n[3] LEDGER MODELS:")
    for m in apps.get_app_config("ledger").get_models():
        print(f"  - ledger.{m.__name__} (Table: {m._meta.db_table})")

# Check Accounts Models (Expenses, Users)
if apps.is_installed("accounts"):
    print("\n[4] ACCOUNTS MODELS:")
    for m in apps.get_app_config("accounts").get_models():
        print(f"  - accounts.{m.__name__} (Table: {m._meta.db_table})")

# Check Reports Models / Services
if apps.is_installed("reports"):
    print("\n[5] REPORTS MODELS:")
    for m in apps.get_app_config("reports").get_models():
        print(f"  - reports.{m.__name__} (Table: {m._meta.db_table})")

# Check AI Insights or Analytics
for app_name in ["ai_insights", "smart_dashboard", "analytics"]:
    if apps.is_installed(app_name):
        print(f"\n[{app_name.upper()} MODELS]:")
        for m in apps.get_app_config(app_name).get_models():
            print(f"  - {app_name}.{m.__name__} (Table: {m._meta.db_table})")

print("\n" * 2)
print("=" * 80)
print("INVENTORY / STOCK LEDGER MODELS SEARCH ACROSS ALL APPS:")
print("=" * 80)
for model in apps.get_models():
    name = model.__name__.lower()
    if any(k in name for k in ["stock", "inventory", "purchase", "item", "cogs", "cost", "return"]):
        print(f"  - {model._meta.app_label}.{model.__name__} (Table: {model._meta.db_table})")
