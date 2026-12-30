import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from payments.models import PaymentGatewayProvider, TenantPaymentGatewayConfig, PaymentWebhookEventLog, PaymentTransaction
from storefront.models import StorePaymentAttempt, StoreSettlement
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder
from commerce.models import Payment as CommercePayment

print("="*70)
print("EXISTING PAYMENT GATEWAY ARCHITECTURAL INVENTORY")
print("="*70)

print("\n1. REGISTERED PAYMENT GATEWAY PROVIDERS:")
for p in PaymentGatewayProvider.objects.all():
    print(f"  Code: {p.provider_code:15} | Name: {p.display_name:25} | Category: {p.provider_category:15} | Enabled: {p.is_enabled}")

print("\n2. TENANT PAYMENT GATEWAY CONFIGURATIONS:")
for cfg in TenantPaymentGatewayConfig.objects.select_related("tenant").all():
    print(f"  ID: {cfg.id} | Tenant: {cfg.tenant.name:20} | Provider: {cfg.provider:12} | Env: {cfg.environment:6} | Active: {cfg.is_active} | LiveSelected: {cfg.is_live_selected}")

print("\n3. STORE PAYMENT ATTEMPTS & SETTLEMENTS (Storefront/Multi-vendor):")
print(f"  StorePaymentAttempt count: {StorePaymentAttempt.objects.count()}")
for spa in StorePaymentAttempt.objects.select_related("order").all()[:5]:
    print(f"    ID: {spa.id} | Order: {spa.order_id} | Provider: {spa.provider} | Status: {spa.status} | Amount: ₹{spa.amount} | Ref: {spa.external_ref}")

print(f"  StoreSettlement count: {StoreSettlement.objects.count()}")
for ss in StoreSettlement.objects.select_related("order").all()[:5]:
    print(f"    ID: {ss.id} | Order: {ss.order_id} | Status: {ss.status} | VendorAmt: ₹{ss.vendor_amount} | Comm: ₹{ss.commission_amount}")

print("\n4. PAYMENT TRANSACTIONS (Central Payments App):")
print(f"  PaymentTransaction count: {PaymentTransaction.objects.count()}")
for pt in PaymentTransaction.objects.select_related("user").all()[:5]:
    print(f"    ID: {pt.id} | User: {pt.user.username} | Mode: {pt.mode} | Status: {pt.status} | Amount: ₹{pt.amount} | Provider: {pt.provider} | OrderID: {pt.gateway_order_id}")

print("\n5. WALLET RECHARGE ORDERS (Linked to Gateways):")
print(f"  WalletRechargeOrder count: {WalletRechargeOrder.objects.count()}")
for ro in WalletRechargeOrder.objects.select_related("user").all()[:5]:
    print(f"    ID: {ro.id} | User: {ro.user.username} | Order: {ro.order_number} | Status: {ro.status} | AmountPaise: {ro.total_amount_paise} | GatewayProvider: {ro.gateway_provider} | OrderID: {ro.gateway_order_id}")

print("\n6. PAYMENT WEBHOOK EVENT LOGS:")
print(f"  PaymentWebhookEventLog count: {PaymentWebhookEventLog.objects.count()}")
for wh in PaymentWebhookEventLog.objects.all()[:5]:
    print(f"    ID: {wh.id} | Provider: {wh.provider} | EventID: {wh.event_id} | Processed: {wh.processed} | Code: {wh.response_code}")

print("="*70)
