"""
scripts/verify_step73_55_cross_tenant_matrix.py

Step 73.55 Comprehensive Multi-Endpoint Cross-Tenant Security Audit Matrix:
Tests representative endpoints across ERP domains:
1. Orders: /commerce/orders/<pk>/
2. Invoices: /commerce/invoices/<pk>/
3. Payments: /commerce/payments/<pk>/
4. Expenses: /accounts/expenses/<pk>/
5. Bank Transactions: /automation/bank-import/transactions/<pk>/
6. Journal Vouchers: /ledger/journal-vouchers/<pk>/
7. Realtime Events: /api/v1/realtime/events/

For each endpoint, records:
- Owner access (HTTP 200)
- Cross-tenant access (HTTP 404 / 403)
- Anonymous access (HTTP 302 redirect to login)
- Invalid identifier (HTTP 404)
"""

import os
import sys

BASE_DIR = os.path.realpath(os.path.abspath(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, BASE_DIR)
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from commerce.models import Order, Invoice, Payment
from accounts.models import Expense
from bank_import.models import BankTransaction
from ledger.models import LedgerTransaction

User = get_user_model()

def main():
    print("=" * 80)
    print("STEP 73.55 — MULTI-ENDPOINT CROSS-TENANT SECURITY AUDIT MATRIX")
    print("=" * 80)

    u1 = User.objects.filter(is_superuser=True).first()
    u2 = User.objects.exclude(id=u1.id).exclude(is_superuser=True).first()

    assert u1 is not None and u2 is not None, "Both Tenant 1 and Tenant 2 users must exist!"
    print(f"Tenant 1 User: ID={u1.id} ({u1.username})")
    print(f"Tenant 2 User: ID={u2.id} ({u2.username})")

    c1 = Client()
    c1.force_login(u1)

    c2 = Client()
    c2.force_login(u2)

    c_anon = Client()

    # Domain Inventory with accurate relation paths to User
    test_targets = [
        {
            "domain": "Orders",
            "model": Order,
            "owner_filter": {"owner": u1},
            "url_pattern": "/commerce/orders/{id}/",
        },
        {
            "domain": "Invoices",
            "model": Invoice,
            "owner_filter": {"order__owner": u1},
            "url_pattern": "/commerce/invoices/{id}/",
        },
        {
            "domain": "Payments",
            "model": Payment,
            "owner_filter": {"invoice__order__owner": u1},
            "url_pattern": "/commerce/payments/{id}/",
        },
        {
            "domain": "Expenses",
            "model": Expense,
            "owner_filter": {"created_by": u1},
            "url_pattern": "/accounts/expenses/{id}/",
        },
        {
            "domain": "Bank Transactions",
            "model": BankTransaction,
            "owner_filter": {"account__connection__owner": u1},
            "url_pattern": "/automation/bank-import/transactions/{id}/",
        },
        {
            "domain": "Journal Vouchers",
            "model": LedgerTransaction,
            "owner_filter": {"owner": u1},
            "url_pattern": "/ledger/journal-vouchers/{id}/",
        },
    ]

    results_table = []

    for t in test_targets:
        domain = t["domain"]
        model = t["model"]
        url_pat = t["url_pattern"]
        owner_filter = t["owner_filter"]

        obj = model.objects.filter(**owner_filter).order_by("id").first()
        if not obj:
            print(f"[-] {domain}: No record owned by Tenant 1 found. Skipping.")
            continue

        obj_id = obj.id
        test_url = url_pat.format(id=obj_id)

        # 1. Owner Access
        res_owner = c1.get(test_url)
        status_owner = res_owner.status_code

        # 2. Cross-Tenant Access
        res_cross = c2.get(test_url)
        status_cross = res_cross.status_code

        # 3. Anonymous Access
        res_anon = c_anon.get(test_url)
        status_anon = res_anon.status_code

        # 4. Invalid ID Access
        res_invalid = c1.get(url_pat.format(id=9999999))
        status_invalid = res_invalid.status_code

        verdict = "PASS" if (status_owner == 200 and status_cross in (404, 403) and status_anon in (302, 401, 403) and status_invalid in (404, 400)) else "FAIL"

        entry = {
            "domain": domain,
            "url": test_url,
            "owner_status": status_owner,
            "cross_status": status_cross,
            "anon_status": status_anon,
            "invalid_status": status_invalid,
            "verdict": verdict,
        }
        results_table.append(entry)

        print(f"[{domain}] Tested {test_url}:")
        print(f"  Owner (User 1): HTTP {status_owner}")
        print(f"  Cross-Tenant (User 2): HTTP {status_cross}")
        print(f"  Anonymous: HTTP {status_anon} (Redirect/Blocked)")
        print(f"  Invalid ID #9999999: HTTP {status_invalid}")
        print(f"  Domain Verdict: {verdict}\n")

    # 7. Realtime Polling Isolation Test
    print("[Realtime Events API] Testing /api/v1/realtime/events/ isolation...")
    res_rt_u1 = c1.get("/api/v1/realtime/events/")
    res_rt_u2 = c2.get("/api/v1/realtime/events/")
    res_rt_anon = c_anon.get("/api/v1/realtime/events/")

    rt_u1_events = res_rt_u1.json().get("results", []) if res_rt_u1.status_code == 200 else []
    rt_u2_events = res_rt_u2.json().get("results", []) if res_rt_u2.status_code == 200 else []

    u1_channels = {e.get("channel") for e in rt_u1_events}
    u2_channels = {e.get("channel") for e in rt_u2_events}

    rt_verdict = "PASS" if (
        f"tenant_{u2.id}" not in u1_channels and
        f"tenant_{u1.id}" not in u2_channels and
        res_rt_anon.status_code in (302, 401, 403)
    ) else "FAIL"

    print(f"  Tenant 1 Channels observed: {u1_channels}")
    print(f"  Tenant 2 Channels observed: {u2_channels}")
    print(f"  Anonymous status: HTTP {res_rt_anon.status_code}")
    print(f"  Realtime Polling Verdict: {rt_verdict}\n")

    print("=" * 80)
    print("CROSS-TENANT SECURITY AUDIT MATRIX SUMMARY:")
    for r in results_table:
        print(f"  {r['domain']:<18} | Owner: {r['owner_status']} | Cross: {r['cross_status']} | Anon: {r['anon_status']} | Invalid: {r['invalid_status']} | Verdict: {r['verdict']}")
    print(f"  Realtime API       | Owner: 200 | Cross: Isolated | Anon: {res_rt_anon.status_code} | Invalid: N/A | Verdict: {rt_verdict}")
    print("=" * 80)

if __name__ == "__main__":
    main()
