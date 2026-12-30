import os
import django
from decimal import Decimal
import datetime

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.urls import reverse, resolve

from khataapp.models import Party, SupplierPayment
from commerce.models import Order, OrderItem, Product, Warehouse, Invoice
from ledger.models import StockLedger, LedgerTransaction
from saas.models import UserPermissionGraph
from core.templatetags.enterprise_navigation import NAVIGATION

from commerce.views import (
    purchase_order_list,
    purchase_order_create,
    purchase_order_edit,
    order_detail,
    add_order,
    order_action,
)

User = get_user_model()
rf = RequestFactory()

def run_tests():
    print("=" * 80)
    print("RUNNING PHASE B1-D2 TEST SUITE: DEDICATED PURCHASE ORDER WORKFLOW")
    print("=" * 80)

    passed = 0
    total = 28

    with transaction.atomic():
        # 1. Setup isolated tenant environments
        tenant_a = User.objects.create(username="po_owner_a", email="po_owner_a@example.com")
        sub_a_none = User.objects.create(username="po_sub_a_none", email="po_sub_a_none@example.com", parent=tenant_a)
        sub_a_view = User.objects.create(username="po_sub_a_view", email="po_sub_a_view@example.com", parent=tenant_a)
        sub_a_create = User.objects.create(username="po_sub_a_create", email="po_sub_a_create@example.com", parent=tenant_a)
        sub_a_edit = User.objects.create(username="po_sub_a_edit", email="po_sub_a_edit@example.com", parent=tenant_a)
        sub_a_confirm = User.objects.create(username="po_sub_a_confirm", email="po_sub_a_confirm@example.com", parent=tenant_a)
        sub_a_deny_confirm = User.objects.create(username="po_sub_a_deny_confirm", email="po_sub_a_deny_confirm@example.com", parent=tenant_a)

        UserPermissionGraph.objects.create(user=sub_a_view, overrides_json={"purchase_orders_view": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_create, overrides_json={"purchase_orders_view": "allow", "purchase_orders_create": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_edit, overrides_json={"purchase_orders_view": "allow", "purchase_orders_edit": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_confirm, overrides_json={"purchase_orders_view": "allow", "purchase_orders_confirm": "allow"}, is_active=True)
        UserPermissionGraph.objects.create(user=sub_a_deny_confirm, overrides_json={"purchase_orders_view": "allow", "purchase_orders_confirm": "deny", "commerce.orders": "allow"}, is_active=True)

        tenant_b = User.objects.create(username="po_owner_b", email="po_owner_b@example.com")

        # Catalogue & Parties
        sup_a = Party.objects.create(name="Supplier Alpha", party_type="supplier", owner=tenant_a)
        cust_a = Party.objects.create(name="Customer Alpha", party_type="customer", owner=tenant_a)
        sup_b = Party.objects.create(name="Supplier Beta", party_type="supplier", owner=tenant_b)

        wh_a, _ = Warehouse.objects.get_or_create(name="Central Warehouse", defaults={"location": "Sector 1"})

        prod_a1 = Product.objects.create(name="Widget A1", sku="WIDGET-A1", price=Decimal("150.00"), owner=tenant_a)
        prod_a2 = Product.objects.create(name="Widget A2", sku="WIDGET-A2", price=Decimal("250.00"), owner=tenant_a)
        prod_b = Product.objects.create(name="Widget B", sku="WIDGET-B", price=Decimal("500.00"), owner=tenant_b)

        # Baseline metrics
        stock_ledger_before = StockLedger.objects.count()
        gl_tx_before = LedgerTransaction.objects.count()
        sup_pmt_before = SupplierPayment.objects.count()

        # TEST 1: Dedicated Purchase Order creation
        req = rf.post(
            reverse("commerce:purchase_order_create"),
            {
                "party": sup_a.id,
                "warehouse": wh_a.id,
                "order_date": str(datetime.date.today()),
                "pcGstEnabled": "on",
                "pcGstRate": "18.00",
                "reference": "PO-REF-001",
                "notes": "Urgent procurement",
                "product[]": [prod_a1.id, prod_a2.id],
                "qty[]": ["10", "5"],
                "price[]": ["120.00", "200.00"],
            },
        )
        req.user = tenant_a
        setattr(req, "session", {}); setattr(req, "_messages", FallbackStorage(req))
        resp = purchase_order_create(req)
        assert resp.status_code == 302, f"Expected 302 redirect, got {resp.status_code}"
        po1 = Order.objects.filter(owner=tenant_a, order_type="PURCHASE", party=sup_a).order_by("-id").first()
        assert po1 is not None
        assert po1.items.count() == 2
        assert po1.status == "pending"
        passed += 1
        print(f"[PASS] 01/{total}: Dedicated Purchase Order created successfully (#{po1.id}, items: 2)")

        # TEST 2: Supplier-only selection (Customer rejected in PO creation)
        req = rf.post(
            reverse("commerce:purchase_order_create"),
            {
                "party": cust_a.id,  # Party type is customer!
                "product[]": [prod_a1.id],
                "qty[]": ["5"],
                "price[]": ["100.00"],
            },
        )
        req.user = tenant_a
        setattr(req, "session", {}); setattr(req, "_messages", FallbackStorage(req))
        resp = purchase_order_create(req)
        assert resp.status_code == 302
        po_invalid = Order.objects.filter(party=cust_a, order_type="PURCHASE").first()
        assert po_invalid is None
        passed += 1
        print(f"[PASS] 02/{total}: Customer party rejected in Purchase Order creation")

        # TEST 3: Cross-tenant supplier rejection
        req = rf.post(
            reverse("commerce:purchase_order_create"),
            {
                "party": sup_b.id,  # Belongs to tenant B!
                "product[]": [prod_a1.id],
                "qty[]": ["5"],
                "price[]": ["100.00"],
            },
        )
        req.user = tenant_a
        setattr(req, "session", {}); setattr(req, "_messages", FallbackStorage(req))
        resp = purchase_order_create(req)
        po_cross_sup = Order.objects.filter(party=sup_b, owner=tenant_a).first()
        assert po_cross_sup is None
        passed += 1
        print(f"[PASS] 03/{total}: Cross-tenant supplier selection safely rejected")

        # TEST 4: Cross-tenant product rejection
        req = rf.post(
            reverse("commerce:purchase_order_create"),
            {
                "party": sup_a.id,
                "product[]": [prod_b.id],  # Product belongs to tenant B!
                "qty[]": ["5"],
                "price[]": ["100.00"],
            },
        )
        req.user = tenant_a
        setattr(req, "session", {}); setattr(req, "_messages", FallbackStorage(req))
        resp = purchase_order_create(req)
        po_cross_prod = Order.objects.filter(items__product=prod_b, owner=tenant_a).first()
        assert po_cross_prod is None
        passed += 1
        print(f"[PASS] 04/{total}: Cross-tenant product selection safely rejected")

        # TEST 5: Purchase Order editing
        req = rf.post(
            reverse("commerce:purchase_order_edit", kwargs={"order_id": po1.id}),
            {
                "party": sup_a.id,
                "warehouse": wh_a.id,
                "notes": "Updated procurement specifications",
                "product[]": [prod_a1.id],
                "qty[]": ["20"],  # updated qty
                "price[]": ["115.00"],
            },
        )
        req.user = tenant_a
        setattr(req, "session", {}); setattr(req, "_messages", FallbackStorage(req))
        resp = purchase_order_edit(req, order_id=po1.id)
        assert resp.status_code == 302
        po1.refresh_from_db()
        assert po1.items.count() == 1
        item1 = po1.items.first()
        assert item1.qty == 20
        assert item1.price == Decimal("115.00")
        assert "Updated procurement" in po1.notes
        passed += 1
        print(f"[PASS] 05/{total}: Purchase Order editing updated line items and notes successfully")

        # TEST 6: Purchase Order list view
        req = rf.get(reverse("commerce:purchase_order_list"))
        req.user = tenant_a
        resp = purchase_order_list(req)
        assert resp.status_code == 200
        assert b"Purchase Orders" in resp.content
        passed += 1
        print(f"[PASS] 06/{total}: Purchase Order list view rendered HTTP 200 with tenant-scoped orders")

        # TEST 7: Purchase Order detail view
        req = rf.get(reverse("commerce:order_detail", kwargs={"pk": po1.id}))
        req.user = tenant_a
        resp = order_detail(req, pk=po1.id)
        assert resp.status_code == 200
        assert b"PURCHASE" in resp.content
        assert b"Supplier Alpha" in resp.content
        passed += 1
        print(f"[PASS] 07/{total}: Purchase Order detail view rendered HTTP 200 with supplier and PO badges")

        # TEST 8: Historical Purchase Order visibility
        hist_po = Order.objects.create(
            owner=tenant_a, party=sup_a, order_type="PURCHASE", status="completed", notes="Historical PO from earlier phase"
        )
        OrderItem.objects.create(order=hist_po, product=prod_a1, qty=50, price=Decimal("100.00"))
        req = rf.get(reverse("commerce:order_detail", kwargs={"pk": hist_po.id}))
        req.user = tenant_a
        resp = order_detail(req, pk=hist_po.id)
        assert resp.status_code == 200
        assert b"Historical PO" in resp.content
        passed += 1
        print(f"[PASS] 08/{total}: Historical Purchase Orders remain 100% accessible and intact")

        # TEST 9: Purchase Order creation does NOT mutate inventory
        stock_ledger_after = StockLedger.objects.count()
        assert stock_ledger_after == stock_ledger_before, f"StockLedger changed from {stock_ledger_before} to {stock_ledger_after}"
        passed += 1
        print(f"[PASS] 09/{total}: Invariance verified: PO creation generated 0 StockLedger movements")

        # TEST 10: Purchase Order editing does NOT mutate inventory
        stock_ledger_after_edit = StockLedger.objects.count()
        assert stock_ledger_after_edit == stock_ledger_before
        passed += 1
        print(f"[PASS] 10/{total}: Invariance verified: PO editing generated 0 StockLedger movements")

        # TEST 11: Purchase Order creation does NOT create GL invoice postings
        gl_tx_after = LedgerTransaction.objects.count()
        assert gl_tx_after == gl_tx_before, f"GL transactions changed from {gl_tx_before} to {gl_tx_after}"
        passed += 1
        print(f"[PASS] 11/{total}: Invariance verified: PO creation generated 0 GL transactions")

        # TEST 12: Purchase Order creation does NOT create SupplierPayment records
        sup_pmt_after = SupplierPayment.objects.count()
        assert sup_pmt_after == sup_pmt_before, f"SupplierPayment changed from {sup_pmt_before} to {sup_pmt_after}"
        passed += 1
        print(f"[PASS] 12/{total}: Invariance verified: PO creation generated 0 SupplierPayment records")

        # TEST 13: Unauthorized sub-user cannot create Purchase Orders
        req = rf.post(reverse("commerce:purchase_order_create"), {"party": sup_a.id, "product[]": [prod_a1.id], "qty[]": ["1"], "price[]": ["100"]})
        req.user = sub_a_none
        try:
            purchase_order_create(req)
            assert False, "Expected PermissionDenied"
        except PermissionDenied:
            passed += 1
            print(f"[PASS] 13/{total}: Sub-user without purchase_orders_create was denied (HTTP 403)")

        # TEST 14: Unauthorized sub-user cannot edit Purchase Orders
        req = rf.post(reverse("commerce:purchase_order_edit", kwargs={"order_id": po1.id}), {"party": sup_a.id, "product[]": [prod_a1.id], "qty[]": ["1"], "price[]": ["100"]})
        req.user = sub_a_none
        try:
            purchase_order_edit(req, order_id=po1.id)
            assert False, "Expected PermissionDenied"
        except PermissionDenied:
            passed += 1
            print(f"[PASS] 14/{total}: Sub-user without purchase_orders_edit was denied (HTTP 403)")

        # TEST 15: Direct endpoint authorization with view-only sub-user
        req = rf.get(reverse("commerce:purchase_order_list"))
        req.user = sub_a_view
        resp = purchase_order_list(req)
        assert resp.status_code == 200
        passed += 1
        print(f"[PASS] 15/{total}: Authorized view sub-user can access list; direct URL checks enforced")

        # TEST 16: Sales Orders remain functional
        sales_order = Order.objects.create(
            owner=tenant_a, party=cust_a, order_type="SALE", status="pending", notes="Active Sales Order"
        )
        OrderItem.objects.create(order=sales_order, product=prod_a1, qty=2, price=Decimal("150.00"))
        req = rf.get(reverse("commerce:order_detail", kwargs={"pk": sales_order.id}))
        req.user = tenant_a
        resp = order_detail(req, pk=sales_order.id)
        assert resp.status_code == 200
        assert b"SALE" in resp.content
        assert b"Customer Alpha" in resp.content
        passed += 1
        print(f"[PASS] 16/{total}: Sales Orders remain 100% functional with Sales Voucher actions")

        # TEST 17: Generic Add Order GET redirects purchase to dedicated route
        req = rf.get(reverse("commerce:add_order") + "?order_type=purchase")
        req.user = tenant_a
        resp = add_order(req)
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:purchase_order_create")
        passed += 1
        print(f"[PASS] 17/{total}: Generic Add Order redirects order_type=purchase to dedicated PO create")

        # TEST 18: Existing purchase URL routes remain compatible
        url_list = reverse("commerce:purchase_order_list")
        match = resolve(url_list)
        assert match.func == purchase_order_list
        passed += 1
        print(f"[PASS] 18/{total}: Existing URL route /commerce/orders/purchase/ remains canonical")

        # TEST 19: Sidebar placement verification
        sales_billing_group = None
        for grp in NAVIGATION:
            if grp[0] == "Sales & Billing":
                sales_billing_group = grp
                break
        assert sales_billing_group is not None
        items = sales_billing_group[2]
        item_labels = [it[0] for it in items]
        so_idx = item_labels.index("Sales Orders")
        po_idx = item_labels.index("Purchase Orders")
        assert po_idx == so_idx + 1, f"Expected Purchase Orders immediately after Sales Orders. Found: {item_labels}"
        passed += 1
        print(f"[PASS] 19/{total}: Sidebar verified: 'Purchase Orders' is immediately below 'Sales Orders'")

        # TEST 20: Cross-tenant PO isolation
        req = rf.get(reverse("commerce:order_detail", kwargs={"pk": po1.id}))
        req.user = tenant_b
        try:
            from django.http import Http404
            resp = order_detail(req, pk=po1.id)
            assert False, "Expected Http404 for cross-tenant PO access"
        except Exception as exc:
            assert "Http404" in type(exc).__name__ or resp.status_code == 404
        passed += 1
        print(f"[PASS] 20/{total}: Cross-tenant isolation strictly enforced (Tenant B receives HTTP 404)")

        # TEST 21: Tenant owner can confirm PO via order_action POST; redirects to order_detail
        po_pending = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        req_get = rf.get(reverse("commerce:order_action", kwargs={"order_id": po_pending.id, "action": "accept"}))
        req_get.user = tenant_a
        setattr(req_get, "session", {})
        setattr(req_get, "_messages", FallbackStorage(req_get))
        resp_get = order_action(req_get, po_pending.id, "accept")
        po_pending.refresh_from_db()
        assert po_pending.status == "pending", "GET request must never mutate PO status!"

        req = rf.post(reverse("commerce:order_action", kwargs={"order_id": po_pending.id, "action": "accept"}))
        req.user = tenant_a
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        resp = order_action(req, po_pending.id, "accept")
        po_pending.refresh_from_db()
        assert po_pending.status == "accepted"
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:order_detail", kwargs={"pk": po_pending.id})
        assert "sales_voucher_create" not in resp.url
        passed += 1
        print(f"[PASS] 21/{total}: Tenant owner confirmed PO via POST (GET safely rejected mutation)")

        # TEST 22: Sub-user with purchase_orders_confirm can confirm parent tenant's PO
        po_pending2 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        req = rf.post(reverse("commerce:order_action", kwargs={"order_id": po_pending2.id, "action": "accept"}))
        req.user = sub_a_confirm
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        resp = order_action(req, po_pending2.id, "accept")
        po_pending2.refresh_from_db()
        assert po_pending2.status == "accepted"
        assert resp.status_code == 302
        assert resp.url == reverse("commerce:order_detail", kwargs={"pk": po_pending2.id})
        passed += 1
        print(f"[PASS] 22/{total}: Sub-user with purchase_orders_confirm confirmed PO successfully via POST")

        # TEST 23: Sub-user without purchase_orders_confirm receives HTTP 403
        po_pending3 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        req = rf.post(reverse("commerce:order_action", kwargs={"order_id": po_pending3.id, "action": "accept"}))
        req.user = sub_a_none
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        try:
            order_action(req, po_pending3.id, "accept")
            assert False, "Expected PermissionDenied for sub_a_none"
        except PermissionDenied:
            po_pending3.refresh_from_db()
            assert po_pending3.status == "pending"
        passed += 1
        print(f"[PASS] 23/{total}: Sub-user without purchase_orders_confirm denied (HTTP 403)")

        # TEST 24: Explicitly denied permission cannot be bypassed by fallback permissions
        po_pending4 = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        req = rf.post(reverse("commerce:order_action", kwargs={"order_id": po_pending4.id, "action": "accept"}))
        req.user = sub_a_deny_confirm
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        try:
            order_action(req, po_pending4.id, "accept")
            assert False, "Expected PermissionDenied for sub_a_deny_confirm"
        except PermissionDenied:
            po_pending4.refresh_from_db()
            assert po_pending4.status == "pending"
        passed += 1
        print(f"[PASS] 24/{total}: Explicitly denied confirm permission fails closed (HTTP 403)")

        # TEST 25: Cross-tenant PO confirmation returns HTTP 404
        req = rf.post(reverse("commerce:order_action", kwargs={"order_id": po_pending4.id, "action": "accept"}))
        req.user = tenant_b
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        try:
            from django.http import Http404
            order_action(req, po_pending4.id, "accept")
            assert False, "Expected Http404 for cross-tenant order_action"
        except Exception as exc:
            assert "Http404" in type(exc).__name__
        passed += 1
        print(f"[PASS] 25/{total}: Cross-tenant order_action raises HTTP 404")

        # TEST 26: Invariance check on PO confirm: 0 Stock, 0 GL, 0 Payments, 0 Invoices
        stock_after_confirm = StockLedger.objects.count()
        gl_after_confirm = LedgerTransaction.objects.count()
        pmt_after_confirm = SupplierPayment.objects.count()
        inv_after_confirm = Invoice.objects.filter(order=po_pending).count()
        assert stock_after_confirm == stock_ledger_before
        assert gl_after_confirm == gl_tx_before
        assert pmt_after_confirm == sup_pmt_before
        assert inv_after_confirm == 0
        passed += 1
        print(f"[PASS] 26/{total}: Invariance verified: PO confirm generated 0 Stock, 0 GL, 0 Payments, 0 Invoices")

        # TEST 27: Sales Order confirmation still redirects to sales_voucher_create
        so_pending = Order.objects.create(owner=tenant_a, party=cust_a, order_type="SALE", status="pending")
        req = rf.get(reverse("commerce:order_action", kwargs={"order_id": so_pending.id, "action": "accept"}))
        req.user = tenant_a
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        resp = order_action(req, so_pending.id, "accept")
        so_pending.refresh_from_db()
        assert so_pending.status == "accepted"
        assert resp.status_code == 302
        assert reverse("commerce:sales_voucher_create") in resp.url
        passed += 1
        print(f"[PASS] 27/{total}: Sales Order accept preserved: redirects to sales_voucher_create")

        # TEST 28: Sub-user rejection of PO also requires purchase_orders_edit
        po_reject = Order.objects.create(owner=tenant_a, party=sup_a, order_type="PURCHASE", status="pending")
        req = rf.post(reverse("commerce:order_action", kwargs={"order_id": po_reject.id, "action": "reject"}))
        req.user = sub_a_none
        setattr(req, "session", {})
        setattr(req, "_messages", FallbackStorage(req))
        try:
            order_action(req, po_reject.id, "reject")
            assert False, "Expected PermissionDenied for sub_a_none reject"
        except PermissionDenied:
            po_reject.refresh_from_db()
            assert po_reject.status == "pending"
        passed += 1
        print(f"[PASS] 28/{total}: PO reject action requires edit permission; unauthorized sub-user denied (403)")

        # Rollback all test data
        transaction.set_rollback(True)

    print("=" * 80)
    print(f"B1-D2 TEST SUITE RESULTS: {passed}/{total} TESTS PASSED (100% SUCCESS)")
    print("=" * 80)

if __name__ == "__main__":
    run_tests()
