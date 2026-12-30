import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.apps import apps
from django.conf import settings

print("=" * 80)
print("PHASE 1: AUDIT OF EXISTING PAYMENT GATEWAY & SUBSCRIPTION ARCHITECTURE")
print("=" * 80)

# 1. Registered Apps related to payment / billing / storefront / commerce / pos
print("\n[1] INSTALLED APPS RELATED TO PAYMENTS:")
for app in apps.get_app_configs():
    if any(k in app.name.lower() for k in ['pay', 'bill', 'commerc', 'store', 'pos', 'selfcheck', 'wallet']):
        print(f"  - {app.name} ({app.path})")

# 2. Inspect Models for Payment / Gateway / Subscription
print("\n[2] RELEVANT MODELS & FIELDS:")
target_models = ['PaymentGateway', 'Payment', 'BillingInvoice', 'Subscription', 'Order', 'Invoice']
for model_name in target_models:
    for model in apps.get_models():
        if model.__name__.lower() == model_name.lower():
            fields = [f.name for f in model._meta.get_fields() if not f.is_relation or f.one_to_one or f.many_to_one]
            print(f"\nModel: {model._meta.app_label}.{model.__name__} (Table: {model._meta.db_table})")
            print(f"  Fields: {', '.join(fields[:15])}...")

# 3. Check existing PaymentGateway instances
try:
    from billing.models import PaymentGateway
    print("\n[3] EXISTING PaymentGateway CONFIGURATIONS (billing.models):")
    for gw in PaymentGateway.objects.all():
        print(f"  ID: {gw.id}, Name: {gw.name}, Provider: {gw.provider}, Active: {gw.active}")
except Exception as e:
    print(f"Error querying PaymentGateway: {e}")

# 4. Check storefront payment services
print("\n[4] STOREFRONT PAYMENT SERVICES:")
sf_path = BASE_DIR / "storefront" / "services" / "payments"
if sf_path.exists():
    for f in sf_path.iterdir():
        print(f"  - {f.name}")
else:
    print("  Storefront payments dir does not exist.")

# 5. Check payments app
payments_app_path = BASE_DIR / "payments"
if payments_app_path.exists():
    print("\n[5] 'payments' APP FILES:")
    for root, dirs, files in os.walk(payments_app_path):
        for f in files:
            if f.endswith('.py'):
                print(f"  - {os.path.relpath(os.path.join(root, f), str(BASE_DIR))}")

