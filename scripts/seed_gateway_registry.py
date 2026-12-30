"""
Seed default PaymentGatewayProvider records into the Global Gateway Registry.
Provides verified official signup URLs, documentation, countries, currencies, and schemas.
"""
import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from payments.models import PaymentGatewayProvider

PROVIDERS_SEED = [
    {
        "provider_code": "razorpay",
        "display_name": "Razorpay",
        "description": "Full-stack payment aggregator in India: UPI, Credit/Debit Cards, Netbanking, PayLater, and Wallets.",
        "logo_icon": "bi-lightning-charge-fill",
        "provider_category": PaymentGatewayProvider.Category.AGGREGATOR,
        "official_website": "https://razorpay.com",
        "signup_url": "https://dashboard.razorpay.com/signup",
        "developer_documentation_url": "https://razorpay.com/docs/payments/payment-gateway/",
        "support_url": "https://razorpay.com/support/",
        "supported_countries": ["IN"],
        "supported_currencies": ["INR", "USD", "EUR", "GBP", "AED", "SGD"],
        "supported_payment_methods": ["upi", "card", "netbanking", "wallet", "qr"],
        "supported_environments": ["test", "live"],
        "credential_schema": {
            "fields": [
                {"name": "key_id", "label": "Key ID", "type": "text", "required": True, "placeholder": "rzp_test_xxxxxx"},
                {"name": "key_secret", "label": "Key Secret", "type": "password", "required": True, "placeholder": "Key Secret"},
                {"name": "webhook_secret", "label": "Webhook Secret", "type": "password", "required": False, "placeholder": "Webhook Secret"}
            ]
        },
        "display_priority": 10,
        "is_enabled": True
    },
    {
        "provider_code": "phonepe",
        "display_name": "PhonePe",
        "description": "India's leading UPI payments platform with high transaction success rates and dynamic UPI QR.",
        "logo_icon": "bi-phone-fill",
        "provider_category": PaymentGatewayProvider.Category.UPI_ONLY,
        "official_website": "https://www.phonepe.com",
        "signup_url": "https://www.phonepe.com/business-solutions/payment-gateway/",
        "developer_documentation_url": "https://developer.phonepe.com/v1/reference/standard-checkout-overview",
        "support_url": "https://support.phonepe.com",
        "supported_countries": ["IN"],
        "supported_currencies": ["INR"],
        "supported_payment_methods": ["upi", "qr", "card"],
        "supported_environments": ["test", "live"],
        "credential_schema": {
            "fields": [
                {"name": "merchant_id", "label": "Merchant ID", "type": "text", "required": True, "placeholder": "PGTESTPAYUAT"},
                {"name": "salt_key", "label": "Salt Key / API Key", "type": "password", "required": True, "placeholder": "Salt Key"},
                {"name": "salt_index", "label": "Salt Index", "type": "text", "required": True, "default": "1"}
            ]
        },
        "display_priority": 20,
        "is_enabled": True
    },
    {
        "provider_code": "paytm",
        "display_name": "Paytm",
        "description": "Trusted Indian payment solution supporting Paytm Wallet, UPI, Cards, and Netbanking.",
        "logo_icon": "bi-wallet2",
        "provider_category": PaymentGatewayProvider.Category.AGGREGATOR,
        "official_website": "https://business.paytm.com",
        "signup_url": "https://business.paytm.com/payment-gateway",
        "developer_documentation_url": "https://developer.paytm.com/docs/",
        "support_url": "https://paytm.com/care",
        "supported_countries": ["IN"],
        "supported_currencies": ["INR"],
        "supported_payment_methods": ["wallet", "upi", "card", "netbanking"],
        "supported_environments": ["test", "live"],
        "credential_schema": {
            "fields": [
                {"name": "mid", "label": "Merchant ID (MID)", "type": "text", "required": True, "placeholder": "Merchant ID"},
                {"name": "merchant_key", "label": "Merchant Key", "type": "password", "required": True, "placeholder": "Merchant Key"},
                {"name": "website", "label": "Website Name", "type": "text", "required": True, "default": "DEFAULT"}
            ]
        },
        "display_priority": 30,
        "is_enabled": True
    },
    {
        "provider_code": "payu",
        "display_name": "PayU",
        "description": "Leading payment aggregator across emerging markets providing seamless checkouts and high conversion.",
        "logo_icon": "bi-shield-check",
        "provider_category": PaymentGatewayProvider.Category.AGGREGATOR,
        "official_website": "https://payu.in",
        "signup_url": "https://onboarding.payu.in/",
        "developer_documentation_url": "https://devguide.payu.in/",
        "support_url": "https://help.payu.in/",
        "supported_countries": ["IN", "PL", "RO", "TR", "ZA"],
        "supported_currencies": ["INR", "USD", "EUR", "PLN"],
        "supported_payment_methods": ["card", "netbanking", "upi", "wallet"],
        "supported_environments": ["test", "live"],
        "credential_schema": {
            "fields": [
                {"name": "merchant_key", "label": "Merchant Key", "type": "text", "required": True, "placeholder": "Merchant Key"},
                {"name": "merchant_salt", "label": "Merchant Salt", "type": "password", "required": True, "placeholder": "Merchant Salt"}
            ]
        },
        "display_priority": 40,
        "is_enabled": True
    },
    {
        "provider_code": "cashfree",
        "display_name": "Cashfree",
        "description": "Modern API-first payment gateway with instant auto-collect, dynamic QR, cards, and payouts.",
        "logo_icon": "bi-cash-stack",
        "provider_category": PaymentGatewayProvider.Category.AGGREGATOR,
        "official_website": "https://www.cashfree.com",
        "signup_url": "https://merchant.cashfree.com/merchants/signup",
        "developer_documentation_url": "https://docs.cashfree.com/docs/payment-gateway-overview",
        "support_url": "https://support.cashfree.com",
        "supported_countries": ["IN", "AE", "US"],
        "supported_currencies": ["INR", "USD", "AED", "EUR"],
        "supported_payment_methods": ["upi", "card", "netbanking", "wallet", "qr"],
        "supported_environments": ["test", "live"],
        "credential_schema": {
            "fields": [
                {"name": "app_id", "label": "Client / App ID", "type": "text", "required": True, "placeholder": "App ID"},
                {"name": "secret_key", "label": "Secret Key", "type": "password", "required": True, "placeholder": "Secret Key"}
            ]
        },
        "display_priority": 50,
        "is_enabled": True
    }
]

created_count = 0
updated_count = 0

for data in PROVIDERS_SEED:
    p_code = data["provider_code"]
    obj, created = PaymentGatewayProvider.objects.update_or_create(
        provider_code=p_code,
        defaults=data
    )
    if created:
        created_count += 1
    else:
        updated_count += 1
    print(f"[{'CREATED' if created else 'UPDATED'}] {obj.display_name} -> Signup: {obj.signup_url}")

print(f"\nDone! Seeded: {created_count} created, {updated_count} updated.")

