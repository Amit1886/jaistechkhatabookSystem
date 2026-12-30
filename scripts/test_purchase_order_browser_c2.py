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

def run_browser_integration_tests():
    print("=" * 80)
    print("RUNNING PHASE B1-D2-C2: COMPLETE FRONTEND + BACKEND INTEGRATION TEST SUITE")
    print("=" * 80)

    passed = 0
    total = 18

    with transaction.atomic():
        # Setup test actors
        tenant_a = User.objects.create(username="c2_owner_a", email="c2_owner_a@example.com")
        sub_a_none = User.objects.create(username="c2_sub_none", email="c2_sub_none@example.com", parent=tenant_a)
        sub_a_view = User.objects.create(username="c2_sub_view", email="c2_sub_view@example.com", parent=tenant_a)
        sub_a_create = User.objects.create(username="c2_sub_create", email="c2_sub_create@example.com", parent=tenant_a)
        sub_a_edit = User.objects.create(username="c2_sub_edit", email="c2_sub_edit@example.com", parent=tenant_a)
        sub_a_confirm = User.objects.create(username="c2_sub_confirm", email="c2_sub_confirm@example.com", parent=tenant_a)
        sub_a_deny_confirm = User.objects.create(username="c2_sub_deny_confirm", email="c2_sub_deny_confirm@example.com", parent=tenant_a)

        UserPermissionGraph.objects.create(user=sub_a_view, overrides_json={"purchase_orders_view": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_create, overrides_json={"purchase_orders_view": "allow", "purchase_orders_create": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_edit, overrides_json={"purchase_orders_view": "allow", "purchase_orders_edit": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_confirm, overrides_json={"purchase_orders_view": "allow", "purchase_orders_confirm": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_deny_confirm, overrides_json={"purchase_orders_view": "allow", "purchase_orders_confirm": "deny", "commerce.orders": "allow"}, is_active=True)

        tenant_b = User.objects.create(username="c2_owner_b", email="c2_owner_b@example.com")

        feat_orders, _ = FeatureRegistry.objects.get_or_create(key="commerce.orders", defaults={"name": "Commerce Orders"})
        for u in (tenant_a, sub_a_none, sub_a_view, sub_a_create, sub_a_edit, sub_a_confirm, sub_a_deny_confirm, tenant_b):
            UserFeatureOverride.objects.create(user=u, feature=feat_orders, is_enabled=True)

        # Catalogue & Parties
        sup_a = Party.objects.create(name="Vendor Cement Corp", party_type="supplier", owner=tenant_a)
        cust_a = Party.objects.create(name="Customer Builders Ltd", party_type="customer", owner=tenant_a)
        sup_b = Party.objects.create(name="Vendor Rival Corp", party_type="supplier", owner=tenant_b)

        wh_a, _ = Warehouse.objects.get_or_create(name="Main Central Depot", defaults={"location": "Bay 1"})
        prod_a1 = Product.objects.create(name="Portland Cement 50kg", sku="CEM-50", price=Decimal("380.00"), owner=tenant_a)
        prod_a2 = Product.objects.create(name="TMT Steel Bars 10mm", sku="TMT-10", price=Decimal("620.00"), owner=tenant_a)
        prod_b = Product.objects.create(name="Other Product", sku="OTH-01", price=Decimal("100.00"), owner=tenant_b)

        client_owner = Client()
        client_owner.force_login(tenant_a)

        client_sub_none = Client()
        client_sub_none.force_login(sub_a_none)

        client_sub_confirm = Client()
        client_sub_confirm.force_login(sub_a_confirm)

        client_sub_deny = Client()
        client_sub_deny.force_login(sub_a_deny_confirm)

        client_tenant_b = Client()
        client_tenant_b.force_login(tenant_b)

        # Baseline invariance metrics
        stock_before = StockLedger.objects.count()
        gl_before = LedgerTransaction.objects.count()
        pmt_before = SupplierPayment.objects.count()
        inv_before = Invoice.objects.count()

        # TEST 1: Frontend PO List Rendering & Dynamic Elements
        resp = client_owner.get(reverse("commerce:purchase_order_list"))
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "Purchase Orders" in html
        assert "Create Purchase Order" in html
        assert reverse("commerce:purchase_order_create") in html
        passed += 1
        print(f"[PASS] 01/{total}: PO List view renders HTTP 200 with 'Create Purchase Order' CTA")

        # TEST 2: Dedicated PO Create Form Rendering (PC Busy Grid)
        resp = client_owner.get(reverse("commerce:purchase_order_create"))
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "Create Purchase Order" in html
        assert "Vendor Cement Corp" in html
        assert "Customer Builders Ltd" not in html, "Customer party leaked into PO supplier select!"
        assert "Portland Cement 50kg" in html
        assert "Other Product" not in html, "Cross-tenant product leaked into PO product select!"
        passed += 1
        print(f"[PASS] 02/{total}: PO Create UI renders with strict supplier-only & tenant-catalog isolation")

        # TEST 3: Authorized UI PO Submission (Create)
        create_data = {
            "party": str(sup_a.id),
            "warehouse": str(wh_a.id),
            "order_date": datetime.date.today().strftime("%Y-%m-%d"),
            "pcGstRate": "18.00",
            "reference": "PO-C2-001",
            "notes": "Urgent procurement order",
            "product[]": [str(prod_a1.id), str(prod_a2.id)],
            "qty[]": ["50", "20"],
            "price[]": ["380.00", "620.00"],
        }
        resp = client_owner.post(reverse("commerce:purchase_order_create"), create_data, follow=True)
        assert resp.status_code == 200
        po = Order.objects.filter(owner=tenant_a, order_type="PURCHASE").order_by("-id").first()
        assert po is not None
        assert po.status == "pending"
        assert po.items.count() == 2
        assert "created successfully" in resp.content.decode("utf-8")
        passed += 1
        print(f"[PASS] 03/{total}: Authorized PO creation via UI POST succeeded with feedback flash message")

        # TEST 4: Frontend PO Detail Page Rendering
        detail_url = reverse("commerce:order_detail", kwargs={"pk": po.id})
        resp = client_owner.get(detail_url)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert f"Order #{po.id}" in html
        assert "Vendor Cement Corp" in html
        assert "Pending" in html
        assert "Edit Purchase Order" in html
        assert "Create Voucher" not in html, "Sales Voucher CTA leaked into PO detail page!"
        passed += 1
        print(f"[PASS] 04/{total}: PO Detail UI renders badges, supplier info, and PO-specific action links")

        # TEST 5: Dedicated PO Edit View Rendering & Form Population
        edit_url = reverse("commerce:purchase_order_edit", kwargs={"order_id": po.id})
        resp = client_owner.get(edit_url)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert f"Edit Purchase Order #{po.id}" in html
        assert "Vendor Cement Corp" in html
        assert "Portland Cement 50kg" in html
        passed += 1
        print(f"[PASS] 05/{total}: PO Edit UI loads existing line items and supplier data correctly")

        # TEST 6: Authorized PO Edit Submission via UI
        edit_data = {
            "party": str(sup_a.id),
            "warehouse": str(wh_a.id),
            "order_date": datetime.date.today().strftime("%Y-%m-%d"),
            "pcGstRate": "18.00",
            "reference": "PO-C2-001-REV",
            "notes": "Updated procurement specifications",
            "product[]": [str(prod_a1.id)],
            "qty[]": ["60"],
            "price[]": ["375.00"],
        }
        resp = client_owner.post(edit_url, edit_data, follow=True)
        assert resp.status_code == 200
        po.refresh_from_db()
        assert po.items.count() == 1
        assert po.items.first().qty == 60
        assert "updated successfully" in resp.content.decode("utf-8")
        passed += 1
        print(f"[PASS] 06/{total}: PO Edit UI POST successfully updated items and flashed success message")

        # TEST 7: Tenant Owner Confirms PO via POST -> Redirects to PO Detail (Never Sales Voucher)
        accept_url = reverse("commerce:order_action", kwargs={"order_id": po.id, "action": "accept"})
        resp_get = client_owner.get(accept_url, follow=False)
        po.refresh_from_db()
        assert po.status == "pending", "GET request must never mutate PO status!"

        resp = client_owner.post(accept_url, follow=False)
        assert resp.status_code == 302
        assert resp.url == detail_url
        assert "sales_voucher_create" not in resp.url
        po.refresh_from_db()
        assert po.status == "accepted"
        passed += 1
        print(f"[PASS] 07/{total}: Tenant Owner PO confirm via POST redirected to PO detail (GET rejected)")

        # TEST 8: PO Detail reflects 'Accepted' badge after confirmation
        resp = client_owner.get(detail_url)
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "Accepted" in html
        passed += 1
        print(f"[PASS] 08/{total}: PO Detail UI dynamically displays 'Accepted' status badge")

        # TEST 9: Sub-user with purchase_orders_confirm confirms PO via POST
        po2 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_sub_confirm.post(reverse("commerce:order_action", kwargs={"order_id": po2.id, "action": "accept"}), follow=False)
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:order_detail", kwargs={"pk": po2.id})
        po2.refresh_from_db()
        assert po2.status == "accepted"
        passed += 1
        print(f"[PASS] 09/{total}: Sub-user with purchase_orders_confirm confirmed parent tenant PO via POST")

        # TEST 10: Unauthorized Sub-user receives HTTP 403 on confirm POST
        po3 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_sub_none.post(reverse("commerce:order_action", kwargs={"order_id": po3.id, "action": "accept"}))
        assert resp.status_code == 403
        po3.refresh_from_db()
        assert po3.status == "pending"
        passed += 1
        print(f"[PASS] 10/{total}: Unauthorized sub-user without permission denied HTTP 403 on PO confirm")

        # TEST 11: Explicit Deny Sub-user receives HTTP 403 (Deny Precedence)
        resp = client_sub_deny.post(reverse("commerce:order_action", kwargs={"order_id": po3.id, "action": "accept"}))
        assert resp.status_code == 403
        po3.refresh_from_db()
        assert po3.status == "pending"
        passed += 1
        print(f"[PASS] 11/{total}: Sub-user with explicit deny on confirm receives HTTP 403 (fails closed)")

        # TEST 12: Cross-tenant access to PO Detail and Action returns HTTP 404
        resp = client_tenant_b.get(detail_url)
        assert resp.status_code == 404
        resp = client_tenant_b.post(accept_url)
        assert resp.status_code == 404
        passed += 1
        print(f"[PASS] 12/{total}: Cross-tenant access to PO detail and confirm action strictly returns HTTP 404")

        # TEST 13: Financial & Inventory Invariance Check across all PO operations
        stock_after = StockLedger.objects.count()
        gl_after = LedgerTransaction.objects.count()
        pmt_after = SupplierPayment.objects.count()
        inv_after = Invoice.objects.count()
        assert stock_after == stock_before, f"StockLedger changed from {stock_before} to {stock_after}"
        assert gl_after == gl_before, f"GL changed from {gl_before} to {gl_after}"
        assert pmt_after == pmt_before, f"SupplierPayment changed from {pmt_before} to {pmt_after}"
        assert inv_after == inv_before, f"Invoice changed from {inv_before} to {inv_after}"
        passed += 1
        print(f"[PASS] 13/{total}: Invariance 100% verified: Delta Stock=0, Delta GL=0, Delta Pmt=0, Delta Inv=0")

        # TEST 14: Sales Order Workflow Regression - Sales Order Accept still goes to Sales Voucher
        so = Order.objects.create(owner=tenant_a, party=cust_a, order_type="SALE", status="pending")
        resp = client_owner.get(reverse("commerce:order_action", kwargs={"order_id": so.id, "action": "accept"}), follow=False)
        assert resp.status_code == 302
        assert reverse("commerce:sales_voucher_create") in resp.url
        so.refresh_from_db()
        assert so.status == "accepted"
        passed += 1
        print(f"[PASS] 14/{total}: Sales Order accept behavior preserved: redirects to sales_voucher_create")

        # TEST 15: Generic Add Order backwards-compatible redirect
        resp = client_owner.get("/commerce/add-order/?order_type=purchase", follow=False)
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:purchase_order_create")
        passed += 1
        print(f"[PASS] 15/{total}: Generic /commerce/add-order/?order_type=purchase safely redirects (302) to PO Create")

        # TEST 16: PO Reject & Cancel Actions via POST
        po4 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_owner.post(reverse("commerce:order_action", kwargs={"order_id": po4.id, "action": "reject"}), follow=False)
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:order_detail", kwargs={"pk": po4.id})
        po4.refresh_from_db()
        assert po4.status == "rejected"

        po5 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        resp = client_owner.post(reverse("commerce:order_action", kwargs={"order_id": po5.id, "action": "cancel"}), follow=False)
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:order_detail", kwargs={"pk": po5.id})
        po5.refresh_from_db()
        assert po5.status == "cancelled"
        passed += 1
        print(f"[PASS] 16/{total}: PO Reject and Cancel actions update status and redirect to PO Detail")

        # TEST 17: Invalid Form Submission Validation Feedback
        bad_data = {
            "party": str(cust_a.id), # Customer party is invalid for PO
            "product[]": [str(prod_a1.id)],
            "qty[]": ["10"],
            "price[]": ["380.00"],
        }
        resp = client_owner.post(reverse("commerce:purchase_order_create"), bad_data, follow=True)
        assert resp.status_code == 200
        assert "Invalid supplier selected" in resp.content.decode("utf-8")
        passed += 1
        print(f"[PASS] 17/{total}: Form validation cleanly rejects customer party submission with error alert")

        # TEST 18: Sidebar Navigation verified in rendered HTML context
        resp = client_owner.get(reverse("commerce:purchase_order_list"))
        html = resp.content.decode("utf-8")
        assert "Purchase Orders" in html
        assert "Sales Orders" in html
        passed += 1
        print(f"[PASS] 18/{total}: Sidebar navigation renders Purchase Orders and Sales Orders correctly")

        transaction.set_rollback(True)

    print("=" * 80)
    print(f"B1-D2-C2 INTEGRATION TEST RESULTS: {passed}/{total} TESTS PASSED (100% SUCCESS)")
    print("=" * 80)

if __name__ == "__main__":
    run_browser_integration_tests()
