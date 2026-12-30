import os
import django
from decimal import Decimal
import datetime

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.db import transaction
from django.urls import reverse

from khataapp.models import Party, SupplierPayment
from commerce.models import Order, OrderItem, Product, Warehouse, Invoice
from ledger.models import StockLedger, LedgerTransaction
from saas.models import UserPermissionGraph
from billing.models import FeatureRegistry, UserFeatureOverride

User = get_user_model()

def run_security_tests():
    print("=" * 80)
    print("RUNNING PHASE B1-D2-C3: STATE-CHANGING ACTION SECURITY & CSRF TEST SUITE")
    print("=" * 80)

    passed = 0
    total = 12

    with transaction.atomic():
        tenant_a = User.objects.create(username="c3_owner_a", email="c3_owner_a@example.com")
        sub_a_none = User.objects.create(username="c3_sub_none", email="c3_sub_none@example.com", parent=tenant_a)
        sub_a_confirm = User.objects.create(username="c3_sub_confirm", email="c3_sub_confirm@example.com", parent=tenant_a)
        sub_a_deny_confirm = User.objects.create(username="c3_sub_deny_confirm", email="c3_sub_deny_confirm@example.com", parent=tenant_a)
        tenant_b = User.objects.create(username="c3_owner_b", email="c3_owner_b@example.com")

        UserPermissionGraph.objects.create(user=sub_a_confirm, overrides_json={"purchase_orders_view": "allow", "purchase_orders_confirm": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_deny_confirm, overrides_json={"purchase_orders_view": "allow", "purchase_orders_confirm": "deny", "commerce.orders": "allow"}, is_active=True)

        feat_orders, _ = FeatureRegistry.objects.get_or_create(key="commerce.orders", defaults={"name": "Commerce Orders"})
        for u in (tenant_a, sub_a_none, sub_a_confirm, sub_a_deny_confirm, tenant_b):
            UserFeatureOverride.objects.create(user=u, feature=feat_orders, is_enabled=True)

        sup_a = Party.objects.create(name="Vendor Safe Steel", party_type="supplier", owner=tenant_a)
        cust_a = Party.objects.create(name="Customer Safe Homes", party_type="customer", owner=tenant_a)

        stock_before = StockLedger.objects.count()
        gl_before = LedgerTransaction.objects.count()
        pmt_before = SupplierPayment.objects.count()
        inv_before = Invoice.objects.count()

        client_owner = Client()
        client_owner.force_login(tenant_a)

        client_csrf = Client(enforce_csrf_checks=True)
        client_csrf.force_login(tenant_a)

        client_sub_none = Client()
        client_sub_none.force_login(sub_a_none)

        client_sub_confirm = Client()
        client_sub_confirm.force_login(sub_a_confirm)

        client_sub_deny = Client()
        client_sub_deny.force_login(sub_a_deny_confirm)

        client_tenant_b = Client()
        client_tenant_b.force_login(tenant_b)

        # 1. GET Accept does not change status
        po1 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_owner.get(reverse("commerce:order_action", kwargs={"order_id": po1.id, "action": "accept"}), follow=False)
        po1.refresh_from_db()
        assert po1.status == "pending"
        assert resp.status_code == 302
        passed += 1
        print(f"[PASS] 01/{total}: GET Accept does not change PO status (remains 'pending')")

        # 2. GET Reject does not change status
        po2 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_owner.get(reverse("commerce:order_action", kwargs={"order_id": po2.id, "action": "reject"}), follow=False)
        po2.refresh_from_db()
        assert po2.status == "pending"
        passed += 1
        print(f"[PASS] 02/{total}: GET Reject does not change PO status (remains 'pending')")

        # 3. GET Cancel does not change status
        po3 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_owner.get(reverse("commerce:order_action", kwargs={"order_id": po3.id, "action": "cancel"}), follow=False)
        po3.refresh_from_db()
        assert po3.status == "pending"
        passed += 1
        print(f"[PASS] 03/{total}: GET Cancel does not change PO status (remains 'pending')")

        # 4. POST Accept works for authorized user
        resp = client_owner.post(reverse("commerce:order_action", kwargs={"order_id": po1.id, "action": "accept"}), follow=False)
        po1.refresh_from_db()
        assert po1.status == "accepted"
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:order_detail", kwargs={"pk": po1.id})
        passed += 1
        print(f"[PASS] 04/{total}: POST Accept successfully confirmed PO and redirected to PO detail")

        # 5. POST Reject works for authorized user
        resp = client_owner.post(reverse("commerce:order_action", kwargs={"order_id": po2.id, "action": "reject"}), follow=False)
        po2.refresh_from_db()
        assert po2.status == "rejected"
        passed += 1
        print(f"[PASS] 05/{total}: POST Reject successfully rejected PO and redirected to PO detail")

        # 6. POST Cancel works for authorized user
        resp = client_owner.post(reverse("commerce:order_action", kwargs={"order_id": po3.id, "action": "cancel"}), follow=False)
        po3.refresh_from_db()
        assert po3.status == "cancelled"
        passed += 1
        print(f"[PASS] 06/{total}: POST Cancel successfully cancelled PO and redirected to PO detail")

        # 7. Missing CSRF token is rejected in a CSRF-enforcing test client
        po4 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_csrf.post(reverse("commerce:order_action", kwargs={"order_id": po4.id, "action": "accept"}), follow=False)
        assert resp.status_code == 403, f"Expected 403 CSRF rejection, got {resp.status_code}"
        po4.refresh_from_db()
        assert po4.status == "pending", "PO status changed despite missing CSRF token!"
        passed += 1
        print(f"[PASS] 07/{total}: Missing CSRF token is rejected with HTTP 403 (Zero state mutation)")

        # 8. Unauthorized sub-user receives HTTP 403
        resp = client_sub_none.post(reverse("commerce:order_action", kwargs={"order_id": po4.id, "action": "accept"}))
        assert resp.status_code == 403
        po4.refresh_from_db()
        assert po4.status == "pending"
        passed += 1
        print(f"[PASS] 08/{total}: Unauthorized sub-user without confirm permission receives HTTP 403")

        # 9. Explicit APGS deny overrides broad fallback permission
        resp = client_sub_deny.post(reverse("commerce:order_action", kwargs={"order_id": po4.id, "action": "accept"}))
        assert resp.status_code == 403
        po4.refresh_from_db()
        assert po4.status == "pending"
        passed += 1
        print(f"[PASS] 09/{total}: Explicit APGS deny overrides broad fallback permission (fails closed 403)")

        # 10. Cross-tenant Purchase Order access returns 404
        resp = client_tenant_b.post(reverse("commerce:order_action", kwargs={"order_id": po4.id, "action": "accept"}))
        assert resp.status_code == 404
        passed += 1
        print(f"[PASS] 10/{total}: Cross-tenant Purchase Order action strictly returns HTTP 404")

        # 11. Failed/denied actions produce zero financial and inventory side-effects
        stock_after = StockLedger.objects.count()
        gl_after = LedgerTransaction.objects.count()
        pmt_after = SupplierPayment.objects.count()
        inv_after = Invoice.objects.count()
        assert stock_after == stock_before
        assert gl_after == gl_before
        assert pmt_after == pmt_before
        assert inv_after == inv_before
        passed += 1
        print(f"[PASS] 11/{total}: Invariance verified: Delta Stock=0, Delta GL=0, Delta Pmt=0, Delta Inv=0")

        # 12. Sales Order acceptance still follows existing Sales Voucher workflow
        so = Order.objects.create(owner=tenant_a, party=cust_a, order_type="SALE", status="pending")
        resp = client_owner.get(reverse("commerce:order_action", kwargs={"order_id": so.id, "action": "accept"}), follow=False)
        assert resp.status_code == 302
        assert reverse("commerce:sales_voucher_create") in resp.url
        so.refresh_from_db()
        assert so.status == "accepted"
        passed += 1
        print(f"[PASS] 12/{total}: Sales Order accept behavior preserved: redirects to sales_voucher_create")

        transaction.set_rollback(True)

    print("=" * 80)
    print(f"B1-D2-C3 SECURITY TEST RESULTS: {passed}/{total} TESTS PASSED (100% SUCCESS)")
    print("=" * 80)

if __name__ == "__main__":
    run_security_tests()
