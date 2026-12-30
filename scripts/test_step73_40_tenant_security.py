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
from commerce.models import Invoice, Order
from accounts.models import Expense
from ledger.models import LedgerTransaction

User = get_user_model()
shadab = User.objects.filter(username="Shadab").first()
crm_user = User.objects.filter(username="crm360demo").first()

c_crm = Client()
c_crm.force_login(crm_user)

c_shadab = Client()
c_shadab.force_login(shadab)

c_anon = Client()

print("=================================================================")
print("BILLENTRA STEP 73.40 COMPREHENSIVE TENANT SECURITY MATRIX")
print("=================================================================")

results = []

# 1. Tenant A (crm360demo) accesses Tenant A record (Invoice #1)
r1 = c_crm.get('/commerce/invoices/1/')
results.append(("Tenant A accessing Tenant A HTML page (Invoice #1)", r1.status_code, 200, r1.status_code == 200))

# 2. Tenant B (Shadab) accesses Tenant B record (Invoice #2)
r2 = c_shadab.get('/commerce/invoices/2/')
results.append(("Tenant B accessing Tenant B HTML page (Invoice #2)", r2.status_code, 200, r2.status_code == 200))

# 3. Tenant A (crm360demo) requesting Tenant B record (Invoice #2)
r3 = c_crm.get('/commerce/invoices/2/')
results.append(("Tenant A requesting Tenant B HTML page (Invoice #2 by ID tampering)", r3.status_code, 404, r3.status_code == 404))

# 4. Tenant A requesting Tenant B Order #2
r4 = c_crm.get('/commerce/orders/2/')
results.append(("Tenant A requesting Tenant B Order #2 (ID tampering)", r4.status_code, 404, r4.status_code == 404))

# 5. Tenant A API requesting Tenant A record (Invoice #1)
r5 = c_crm.get('/api/transactions/invoice/1/source-explanation/')
results.append(("Tenant A API requesting Tenant A record (#1)", r5.status_code, 200, r5.status_code == 200 and r5.json().get('status') == 'success'))

# 6. Tenant A API requesting Tenant B record (Invoice #2)
r6 = c_crm.get('/api/transactions/invoice/2/source-explanation/')
results.append(("Tenant A API requesting Tenant B record (#2 ID tampering)", r6.status_code, 404, r6.status_code == 404 and r6.json().get('status') == 'not_found'))

# 7. Tenant A API requesting Tenant B Order #2
r7 = c_crm.get('/api/transactions/order/2/source-explanation/')
results.append(("Tenant A API requesting Tenant B Order #2", r7.status_code, 404, r7.status_code == 404 and r7.json().get('status') == 'not_found'))

# 8. Unauthenticated request to HTML page
r8 = c_anon.get('/commerce/invoices/1/')
results.append(("Unauthenticated request to HTML invoice detail", r8.status_code, 302, r8.status_code == 302))

# 9. Unauthenticated request to Source API
r9 = c_anon.get('/api/transactions/invoice/1/source-explanation/')
results.append(("Unauthenticated request to Source Explanation API", r9.status_code, 302, r9.status_code == 302))

# 10. Non-existent entity ID
r10 = c_crm.get('/api/transactions/invoice/999999/source-explanation/')
results.append(("Non-existent record ID request (Invoice #999999)", r10.status_code, 404, r10.status_code == 404))

# 11. Invalid entity type
r11 = c_crm.get('/api/transactions/unsupported_entity_type/1/source-explanation/')
results.append(("Invalid entity type request", r11.status_code, 404, r11.status_code in (400, 404)))

print(f"{'Test Description':65} | {'Actual':6} | {'Expected':8} | {'Verdict'}")
print("-" * 92)
for desc, code, exp, passed in results:
    print(f"{desc:65} | {code:6} | {str(exp):8} | {'PASS' if passed else 'FAIL'}")
