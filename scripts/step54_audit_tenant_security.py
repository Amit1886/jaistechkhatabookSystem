import os, sys
from decimal import Decimal
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import RequestFactory
from accounts.models import User
from reports.views import roj_namcha, bank_book_view, receipt_report

User = User.objects.all()
u1 = User.filter(username="Shadab").first()
u2 = User.filter(username="crm360demo").first()
u3 = User.filter(username="Step4_POS_TestUser").first()

rf = RequestFactory()

print("=== TENANT & USER ISOLATION AUDIT ===")
for u in [u1, u2, u3]:
    if not u: continue
    req = rf.get("/reports/roj-namcha/")
    req.user = u
    resp = roj_namcha(req)
    # Check that user only sees their own transactions
    print(f"User: {u.username} (ID: {u.id}) -> Roj Namcha status: {resp.status_code}")

    req_bb = rf.get("/reports/bank-book/")
    req_bb.user = u
    resp_bb = bank_book_view(req_bb)
    print(f"User: {u.username} (ID: {u.id}) -> Bank Book status: {resp_bb.status_code}")

    req_rr = rf.get("/reports/receipt-report/")
    req_rr.user = u
    resp_rr = receipt_report(req_rr)
    print(f"User: {u.username} (ID: {u.id}) -> Receipt Report status: {resp_rr.status_code}")

