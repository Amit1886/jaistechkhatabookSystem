import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from django.apps import apps
from django.urls import get_resolver
from django.conf import settings

print("="*70)
print("COMPREHENSIVE PAYMENT GATEWAY INVENTORY SCAN")
print("="*70)

# 1. Search all models related to Payment, Gateway, Transaction, Wallet, Refund, Settlement
print("\n--- 1. PAYMENT & GATEWAY MODELS IN PROJECT ---")
for model in apps.get_models():
    app_label = model._meta.app_label
    model_name = model.__name__
    fields = [f.name for f in model._meta.get_fields()]
    
    # Check if model has payment/gateway attributes
    pay_terms = ["payment", "gateway", "razorpay", "stripe", "wallet", "refund", "settlement", "recharge", "transaction"]
    if any(t in model_name.lower() for t in pay_terms) or any(t in f.lower() for f in fields for t in ["razorpay", "gateway", "txnid", "transaction_id"]):
        count = 0
        try:
            count = model.objects.count()
        except Exception:
            count = "N/A"
        print(f"[{app_label}] {model_name} (Records: {count})")
        print(f"   Fields: {', '.join(fields[:12])}{'...' if len(fields)>12 else ''}")

# 2. Search settings for Payment Gateway credentials
print("\n--- 2. PAYMENT GATEWAY SETTINGS & ENVIRONMENT KEYS ---")
for key in dir(settings):
    if any(k in key.lower() for k in ["razorpay", "payment", "stripe", "cashfree", "paytm", "gateway"]):
        val = getattr(settings, key)
        # Redact secrets
        if isinstance(val, str) and len(val) > 6:
            val_display = val[:3] + "..." + val[-3:]
        else:
            val_display = str(val)
        print(f"  {key} = {val_display}")

# 3. Search all URL patterns for payment, webhook, callback, checkout, refund
print("\n--- 3. PAYMENT & GATEWAY URL ROUTES ---")
resolver = get_resolver()
def scan_urls(patterns, prefix=""):
    routes = []
    for p in patterns:
        if hasattr(p, "url_patterns"):
            routes.extend(scan_urls(p.url_patterns, prefix + str(p.pattern)))
        else:
            full_pattern = prefix + str(p.pattern)
            if any(t in full_pattern.lower() for t in ["payment", "pay", "webhook", "razorpay", "checkout", "callback", "refund", "settle", "wallet"]):
                routes.append((full_pattern, getattr(p, "name", "None"), getattr(p.callback, "__name__", str(p.callback))))
    return routes

found_routes = scan_urls(resolver.url_patterns)
for r, name, view in sorted(found_routes):
    print(f"  Route: /{r.lstrip('^')} | Name: {name} | View: {view}")

print("\n" + "="*70)
print("INVENTORY SCAN COMPLETED")
print("="*70)

