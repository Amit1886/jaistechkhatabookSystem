import os
import sys
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from core.services.clickable_service import transaction_source_explanation_api
from bank_import.models import BankTransaction

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first() or User.objects.first()

rf = RequestFactory()

# 1. Unauthenticated Request
req_unauth = rf.get('/api/transactions/bank_transaction/1/source-explanation/')
from django.contrib.auth.models import AnonymousUser
req_unauth.user = AnonymousUser()
res_unauth = transaction_source_explanation_api(req_unauth, 'bank_transaction', 1)
print(f"Unauthenticated request status: {res_unauth.status_code} (Expected 401 or 403 or redirect)")

# 2. Authenticated Authorized Request
req_auth = rf.get('/api/transactions/bank_transaction/1/source-explanation/')
req_auth.user = shadab
res_auth = transaction_source_explanation_api(req_auth, 'bank_transaction', 1)
print(f"Authorized request status: {res_auth.status_code} (Expected 200)")

# 3. Invalid Entity Type Request
req_invalid = rf.get('/api/transactions/unknown_entity/1/source-explanation/')
req_invalid.user = shadab
res_invalid = transaction_source_explanation_api(req_invalid, 'unknown_entity', 1)
print(f"Invalid entity request status: {res_invalid.status_code} (Expected 404 or 400)")

# 4. Non-Existent Entity ID
req_notfound = rf.get('/api/transactions/bank_transaction/999999/source-explanation/')
req_notfound.user = shadab
res_notfound = transaction_source_explanation_api(req_notfound, 'bank_transaction', 999999)
print(f"Non-existent entity status: {res_notfound.status_code} (Expected 404)")

print("\nAll Security and Tenancy Checks Complete.")
