import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from bank_import.models import ConnectedBank

# List of 14 major Indian banks required by Step 66
MAJOR_BANKS = [
    {"bank_code": "HDFC", "name": "HDFC Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings", "overdraft"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "ICICI", "name": "ICICI Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings", "overdraft"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "SBI", "name": "State Bank of India", "provider_type": "account_aggregator", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": False},
    {"bank_code": "YES", "name": "YES Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "IDFC", "name": "IDFC FIRST Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "BOB", "name": "Bank of Baroda", "provider_type": "account_aggregator", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": False},
    {"bank_code": "PNB", "name": "Punjab National Bank", "provider_type": "account_aggregator", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": False},
    {"bank_code": "AXIS", "name": "Axis Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings", "overdraft"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "KOTAK", "name": "Kotak Mahindra Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "INDUS", "name": "IndusInd Bank", "provider_type": "direct_api", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": True},
    {"bank_code": "UBI", "name": "Union Bank of India", "provider_type": "account_aggregator", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": False},
    {"bank_code": "CANARA", "name": "Canara Bank", "provider_type": "account_aggregator", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": False},
    {"bank_code": "BOI", "name": "Bank of India", "provider_type": "account_aggregator", "supported_account_types": ["current", "savings"], "supports_statements": True, "supports_realtime_balance": True, "supports_payment_initiation": False},
    {"bank_code": "OTHER", "name": "Other Supported Bank (Statement Parser)", "provider_type": "manual_import", "supported_account_types": ["current", "savings", "overdraft"], "supports_statements": True, "supports_realtime_balance": False, "supports_payment_initiation": False},
]

created_count = 0
updated_count = 0

for b_data in MAJOR_BANKS:
    obj, created = ConnectedBank.objects.update_or_create(
        bank_code=b_data["bank_code"],
        defaults={
            "name": b_data["name"],
            "provider_type": b_data["provider_type"],
            "supported_account_types": b_data["supported_account_types"],
            "supports_statements": b_data["supports_statements"],
            "supports_realtime_balance": b_data["supports_realtime_balance"],
            "supports_payment_initiation": b_data["supports_payment_initiation"],
            "is_active": True,
        }
    )
    if created:
        created_count += 1
    else:
        updated_count += 1

print(f"ConnectedBank registry seeded: {created_count} created, {updated_count} updated. Total banks: {ConnectedBank.objects.count()}")

