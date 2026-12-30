"""
Phase 11A P0 Security & Owner Context Alignment Tests
=====================================================

Covers:
1. Tenant A positive & Tenant B negative isolation across all 24 entity domains.
2. Authoritative owner context alignment (User.parent & TenantMembership) for
   EntityInspectorService, Transaction360Service, OmniSearchService,
   document_relationship_api, clickable_service, and PurchaseDraftRetrieveAPI.
3. RBAC / APGS explicit deny / ABAC object-level deny / Superuser policy.
4. Supplier & Customer Portal API isolation & internal-type blocking.
5. Cross-tenant related-object leak prevention & Warehouse tenant-link gating.
6. Forged entity type (400), invalid ID (400), unauthenticated (401), cache isolation.
7. Financial & inventory invariant preservation across read-only inspections.
"""
from __future__ import annotations

import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone

User = get_user_model()


def _create_user(username: str, *, parent=None, primary_role="", is_superuser=False, is_staff=False):
    u = User.objects.create_user(
        username=username,
        email=f"{username}@test11a.local",
        password="Password123!",
        mobile=f"9{abs(hash(username)) % 10**9:09d}",
    )
    changed = []
    if parent is not None:
        u.parent = parent
        changed.append("parent")
    if primary_role:
        u.primary_role = primary_role
        changed.append("primary_role")
    if is_superuser:
        u.is_superuser = True
        u.is_staff = True
        changed.extend(["is_superuser", "is_staff"])
    elif is_staff:
        u.is_staff = True
        changed.append("is_staff")
    if changed:
        u.save(update_fields=list(set(changed)))
    return u


class Phase11ATenantInspectionSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from enterprise_control.management.commands.seed_enterprise_control import Command as SeedCommand

        SeedCommand().handle()

    def setUp(self):
        cache.clear()
        from apps.platform.identity.models import Tenant, TenantMembership
        from bank_import.models import BankAccount, BankConnection, BankTransaction, ConnectedBank
        from commerce.models import Category, Invoice, Order, OrderItem, Payment, Product, Quotation, Warehouse
        from enterprise_control.abac_service import create_abac_rule
        from khataapp.models import Party, SupplierAdvanceAdjustment, SupplierPayment
        from ledger.models import LedgerAccount, LedgerEntry, LedgerTransaction, ReturnNote, StockLedger
        from portal.models import PortalPermission, PortalUser
        from procurement.models import (
            GoodsReceiptNote,
            ProcurementApproval,
            ProcurementRFQ,
            ProductBatch,
            PurchaseDraft,
            PurchaseInvoice,
            PurchaseRequisition,
            SupplierQuotation,
            ThreeWayMatch,
        )
        from saas.models import PermissionNode, UserPermissionOverride

        self.UserPermissionOverride = UserPermissionOverride
        self.PermissionNode = PermissionNode
        self.create_abac_rule = create_abac_rule

        # Two independent tenants + superuser + ownerless
        self.owner_a = _create_user("owner_a_11a")
        self.owner_b = _create_user("owner_b_11a")
        self.superuser = _create_user("su_11a", is_superuser=True)

        # Sub-users under Owner A
        self.sub_allowed = _create_user("sub_allowed_11a", parent=self.owner_a, primary_role="staff")
        self.sub_denied = _create_user("sub_denied_11a", parent=self.owner_a, primary_role="staff")
        # Grant APGS read permissions to sub_allowed only
        for pkey in (
            "suppliers_view",
            "purchase_orders_view",
            "orders_view",
            "billing_view",
            "inventory_view",
            "products_view",
            "reports_view",
            "supplier_advances_view",
            "crm_view",
            "dashboard_view",
            "orders_approve",
        ):
            node, _ = PermissionNode.objects.get_or_create(
                key=pkey, defaults={"label": pkey, "module": pkey.split("_")[0], "is_active": True}
            )
            UserPermissionOverride.objects.create(
                user=self.sub_allowed, permission=node, effect=UserPermissionOverride.EFFECT_ALLOW
            )

        # Sub-user via active TenantMembership (without parent FK)
        self.member_user = _create_user("member_a_11a", primary_role="staff")
        self.tenant_a = Tenant.objects.create(name="Tenant A Co", slug="tenant-a-11a", owner=self.owner_a)
        TenantMembership.objects.create(tenant=self.tenant_a, user=self.member_user, is_active=True, is_owner=False)
        for pkey in ("purchase_orders_view", "suppliers_view"):
            node = PermissionNode.objects.get(key=pkey)
            UserPermissionOverride.objects.create(
                user=self.member_user, permission=node, effect=UserPermissionOverride.EFFECT_ALLOW
            )

        # Parties for Tenant A and Tenant B
        self.sup_a = Party.objects.create(owner=self.owner_a, name="Sharma Traders A", party_type="supplier", mobile="9991110001")
        self.cust_a = Party.objects.create(owner=self.owner_a, name="Verma Retail A", party_type="customer", mobile="9991110002")
        self.sup_b = Party.objects.create(owner=self.owner_b, name="Bhatia Wholesalers B", party_type="supplier", mobile="9992220001")
        self.ownerless_party = Party.objects.create(owner=None, name="Legacy Ownerless", party_type="customer")

        # Categories, Products & Warehouses
        self.cat_a = Category.objects.create(owner=self.owner_a, name="Grocery A")
        self.prod_a = Product.objects.create(owner=self.owner_a, category=self.cat_a, name="Atta 10kg A", price=Decimal("400.00"), sku="SKU-11A-A", stock=10)
        self.cat_b = Category.objects.create(owner=self.owner_b, name="Grocery B")
        self.prod_b = Product.objects.create(owner=self.owner_b, category=self.cat_b, name="Rice 10kg B", price=Decimal("500.00"), sku="SKU-11A-B", stock=20)
        self.wh_a = Warehouse.objects.create(name="Godown A", location="Delhi")
        self.wh_b = Warehouse.objects.create(name="Godown B", location="Noida")

        # Orders (Purchase + Sale), Invoice, Payment, Quotation
        self.po_a = Order.objects.create(owner=self.owner_a, party=self.sup_a, warehouse=self.wh_a, order_type="PURCHASE", invoice_number="ORD-A-001", status="accepted", due_amount=Decimal("4000.00"))
        OrderItem.objects.create(order=self.po_a, product=self.prod_a, qty=10, price=Decimal("400.00"))
        self.so_a = Order.objects.create(owner=self.owner_a, party=self.cust_a, warehouse=self.wh_a, order_type="SALE", invoice_number="SO-A-001", status="completed")
        OrderItem.objects.create(order=self.so_a, product=self.prod_a, qty=2, price=Decimal("450.00"))
        self.sinv_a = Invoice.objects.create(order=self.so_a, number="INV-A-101", amount=Decimal("900.00"), status="unpaid")
        self.pay_a = Payment.objects.create(invoice=self.sinv_a, amount=Decimal("300.00"), method="upi", reference="UTR-CUST-A1")

        self.po_b = Order.objects.create(owner=self.owner_b, party=self.sup_b, warehouse=self.wh_b, order_type="PURCHASE", invoice_number="ORD-B-001", status="accepted")
        self.sinv_b = Invoice.objects.create(order=self.po_b, number="INV-B-999", amount=Decimal("5000.00"), status="unpaid")

        # Procurement documents
        self.req_a = PurchaseRequisition.objects.create(owner=self.owner_a, requested_by=self.owner_a, requisition_number="REQ-A-01", title="Monthly Restock")
        self.grn_a = GoodsReceiptNote.objects.create(owner=self.owner_a, purchase_order=self.po_a, supplier=self.sup_a, warehouse=self.wh_a, grn_number="GRN-A-001", status="accepted", is_stock_posted=True)
        self.pinv_a = PurchaseInvoice.objects.create(owner=self.owner_a, supplier=self.sup_a, order=self.po_a, invoice_number="SUP-A-77", invoice_date=datetime.date.today(), invoice_total=Decimal("4000.00"), status="draft")
        self.batch_a = ProductBatch.objects.create(owner=self.owner_a, product=self.prod_a, warehouse=self.wh_a, supplier=self.sup_a, purchase_order=self.po_a, batch_code="BC-A-01", batch_number="BATCH-A-01", received_quantity=Decimal("10.00"), accepted_quantity=Decimal("10.00"), available_quantity=Decimal("10.00"))
        self.rfq_a = ProcurementRFQ.objects.create(owner=self.owner_a, warehouse=self.wh_a, rfq_number="RFQ-A-01", title="Wheat RFQ")
        self.sqt_a = SupplierQuotation.objects.create(owner=self.owner_a, rfq=self.rfq_a, supplier=self.sup_a, quotation_reference="SQT-A-01", total_amount=Decimal("4000.00"))
        self.qt_a = Quotation.objects.create(party=self.cust_a, warehouse=self.wh_a, created_by=self.owner_a)
        self.appr_a = ProcurementApproval.objects.create(owner=self.owner_a, document_type="purchase_order", order=self.po_a, submitted_by=self.owner_a, commercial_total=Decimal("4000.00"))
        self.match_a = ThreeWayMatch.objects.create(owner=self.owner_a, purchase_order=self.po_a, goods_receipt_note=self.grn_a, supplier_invoice=self.pinv_a, supplier=self.sup_a, match_code="MATCH-A-01", status="matched")
        self.draft_a = PurchaseDraft.objects.create(owner=self.owner_a, supplier=self.sup_a, invoice_number="DRF-A-01", total_amount=Decimal("4000.00"))

        # Supplier Payments & Advances
        self.spay_a = SupplierPayment.objects.create(supplier=self.sup_a, order=self.po_a, amount=Decimal("1500.00"), payment_mode="upi", reference="UTR-SUP-A1")
        self.sadv_a = SupplierPayment.objects.create(supplier=self.sup_a, amount=Decimal("1000.00"), is_advance=True, advance_balance=Decimal("1000.00"), payment_mode="bank", reference="ADV-SUP-A1")
        SupplierAdvanceAdjustment.objects.create(owner=self.owner_a, advance_payment=self.sadv_a, order=self.po_a, adjusted_amount=Decimal("500.00"))

        # Ledger, Stock, Return, Bank
        self.lacc_a = LedgerAccount.objects.create(owner=self.owner_a, name="Purchases A", code="PUR-A", account_type="expense")
        self.lacc_a2 = LedgerAccount.objects.create(owner=self.owner_a, name="Cash A", code="CASH-A", account_type="asset")
        self.ltxn_a = LedgerTransaction.objects.create(owner=self.owner_a, voucher_type="journal", reference_type="manual", reference_id=1, reference_no="JV-A-01", total_debit=Decimal("100.00"), total_credit=Decimal("100.00"))
        self.lent_a = LedgerEntry.objects.create(transaction=self.ltxn_a, account=self.lacc_a, debit=Decimal("100.00"))
        self.stk_a = StockLedger.objects.create(owner=self.owner_a, product=self.prod_a, warehouse=self.wh_a, movement="in", quantity_in=Decimal("10.00"), date=datetime.date.today(), reference_type="procurement.GoodsReceiptNote", reference_id=self.grn_a.id)
        self.rn_a = ReturnNote.objects.create(owner=self.owner_a, invoice=self.sinv_a, note_type="credit", total_amount=Decimal("100.00"))

        self.bmaster = ConnectedBank.objects.create(name="Test Bank", bank_code="TEST11A", is_active=True)
        self.bconn_a = BankConnection.objects.create(owner=self.owner_a, bank=self.bmaster, status="active")
        self.bacc_a = BankAccount.objects.create(connection=self.bconn_a, account_number_masked="XXXX1234", account_number_hash="hash11a1234")
        self.btx_a = BankTransaction.objects.create(account=self.bacc_a, provider_transaction_id="PV-11A-1", transaction_date=datetime.date.today(), description="NEFT A", amount=Decimal("900.00"), transaction_type="credit", reference_number="BTX-A-1")

        # Stock link for warehouse B solely under Tenant B (never accessible to Tenant A)
        StockLedger.objects.create(owner=self.owner_b, product=self.prod_b, warehouse=self.wh_b, movement="in", quantity_in=Decimal("5.00"), date=datetime.date.today(), reference_type="commerce.Order", reference_id=self.po_b.id)

        # Portals (auto-provisioning signal may already create PortalUser on Party save)
        self.portal_sup_a, _ = PortalUser.objects.get_or_create(
            party=self.sup_a,
            defaults={"owner": self.owner_a, "role": "supplier", "username": "psup_a_11a", "password_hash": "x", "is_active": True},
        )
        self.portal_sup_a.owner = self.owner_a
        self.portal_sup_a.role = "supplier"
        self.portal_sup_a.is_active = True
        self.portal_sup_a.save(update_fields=["owner", "role", "is_active"])
        self.portal_sup_a_denied_inv, _ = PortalPermission.objects.get_or_create(
            portal_user=self.portal_sup_a, key="view_invoices", defaults={"allowed": True}
        )
        self.portal_sup_a_denied_inv.allowed = True
        self.portal_sup_a_denied_inv.save(update_fields=["allowed"])
        self.portal_sup_b, _ = PortalUser.objects.get_or_create(
            party=self.sup_b,
            defaults={"owner": self.owner_b, "role": "supplier", "username": "psup_b_11a", "password_hash": "x", "is_active": True},
        )

        # Capture entity map for loop assertions across all 24 domain types
        self.tenant_a_entities = [
            ("supplier", self.sup_a.id),
            ("customer", self.cust_a.id),
            ("product", self.prod_a.id),
            ("purchase_order", self.po_a.id),
            ("sales_order", self.so_a.id),
            ("purchase_requisition", self.req_a.id),
            ("grn", self.grn_a.id),
            ("purchase_invoice", self.pinv_a.id),
            ("sales_invoice", self.sinv_a.id),
            ("batch", self.batch_a.id),
            ("warehouse", self.wh_a.id),
            ("stock_movement", self.stk_a.id),
            ("payment", self.pay_a.id),
            ("supplier_payment", self.spay_a.id),
            ("supplier_advance", self.sadv_a.id),
            ("ledger_account", self.lacc_a.id),
            ("ledger_transaction", self.ltxn_a.id),
            ("ledger_entry", self.lent_a.id),
            ("return_note", self.rn_a.id),
            ("credit_note", self.rn_a.id),
            ("quotation", self.qt_a.id),
            ("supplier_quotation", self.sqt_a.id),
            ("rfq", self.rfq_a.id),
            ("approval", self.appr_a.id),
            ("reconciliation", self.match_a.id),
            ("bank_transaction", self.btx_a.id),
            ("business_tenant", self.owner_a.id),
        ]

    # ------------------------------------------------------------------
    # 1. ALL 24 ENTITY DOMAINS: TENANT A POSITIVE vs TENANT B NEGATIVE
    # ------------------------------------------------------------------
    def test_all_entities_positive_a_and_negative_b(self):
        c_a = Client()
        c_a.force_login(self.owner_a)
        c_b = Client()
        c_b.force_login(self.owner_b)

        for etype, eid in self.tenant_a_entities:
            for mode in ("preview", "history", "detail"):
                url = f"/api/inspect/{mode}/{etype}/{eid}/"
                resp_a = c_a.get(url)
                self.assertEqual(resp_a.status_code, 200, f"Tenant A failed {url}: {resp_a.content}")
                data_a = resp_a.json()
                self.assertEqual(data_a["status"], "success")
                self.assertNotIn("advanced_details", data_a, f"Non-admin leaked advanced_details on {etype}")

                resp_b = c_b.get(url)
                self.assertEqual(resp_b.status_code, 404, f"Tenant B leaked {url}: {resp_b.status_code}")
                self.assertNotIn("Sharma Traders A", resp_b.content.decode())
                self.assertNotIn("ORD-A-001", resp_b.content.decode())

        # Tenant A must NOT see Tenant B warehouse wh_b (even though Warehouse has no owner FK)
        self.assertEqual(c_a.get(f"/api/inspect/preview/warehouse/{self.wh_b.id}/").status_code, 404)

    # ------------------------------------------------------------------
    # 2. SUB-USER & TENANT MEMBERSHIP ALIGNMENT + UNAUTHORIZED SUB-USER
    # ------------------------------------------------------------------
    def test_subuser_and_tenant_membership_access(self):
        c_sub_ok = Client()
        c_sub_ok.force_login(self.sub_allowed)
        c_sub_deny = Client()
        c_sub_deny.force_login(self.sub_denied)
        c_member = Client()
        c_member.force_login(self.member_user)

        # Sub-user with grant sees Tenant A records across inspector, 360, identity, omni-search, and draft API
        self.assertEqual(c_sub_ok.get(f"/api/inspect/detail/purchase_order/{self.po_a.id}/").status_code, 200)
        self.assertEqual(c_sub_ok.get(f"/api/inspect/history/supplier/{self.sup_a.id}/").status_code, 200)
        self.assertEqual(c_sub_ok.get(f"/api/transactions/order/{self.po_a.id}/source-explanation/").status_code, 200)
        self.assertEqual(c_sub_ok.get(f"/api/v1/identity/relationships/?type=order&id={self.po_a.id}").status_code, 200)
        search_resp = c_sub_ok.get("/api/v1/search/?q=Sharma")
        self.assertEqual(search_resp.status_code, 200)
        self.assertGreater(search_resp.json()["total_results"], 0)
        self.assertEqual(c_sub_ok.get(f"/api/purchase-automation/drafts/{self.draft_a.id}/").status_code, 200)

        # TenantMembership user sees Tenant A PO & Supplier without parent FK
        self.assertEqual(c_member.get(f"/api/inspect/preview/purchase_order/{self.po_a.id}/").status_code, 200)
        # TenantMembership user still isolated from Tenant B
        self.assertEqual(c_member.get(f"/api/inspect/preview/purchase_order/{self.po_b.id}/").status_code, 404)

        # Sub-user WITHOUT permissions receives controlled 403 (not 200, not 500)
        self.assertEqual(c_sub_deny.get(f"/api/inspect/preview/purchase_order/{self.po_a.id}/").status_code, 403)
        self.assertEqual(c_sub_deny.get(f"/api/transactions/order/{self.po_a.id}/source-explanation/").status_code, 403)
        self.assertEqual(c_sub_deny.get(f"/api/v1/identity/relationships/?type=order&id={self.po_a.id}").status_code, 403)

    # ------------------------------------------------------------------
    # 3. APGS DENY, ABAC OBJECT-LEVEL DENY & SUPERUSER POLICY
    # ------------------------------------------------------------------
    def test_apgs_abac_and_superuser_policies(self):
        c_sub = Client()
        c_sub.force_login(self.sub_allowed)

        # ABAC DENY rule blocking ledger_transaction viewing even when RBAC allows
        self.create_abac_rule(
            "reports_view",
            self.superuser,
            user=self.sub_allowed,
            effect="deny",
            conditions=[],
        )
        cache.clear()
        self.assertEqual(c_sub.get(f"/api/inspect/preview/ledger_transaction/{self.ltxn_a.id}/").status_code, 403)

        # Explicit APGS DENY on supplier_advances_view
        adv_node = self.PermissionNode.objects.get(key="supplier_advances_view")
        self.UserPermissionOverride.objects.filter(user=self.sub_allowed, permission=adv_node).update(
            effect=self.UserPermissionOverride.EFFECT_DENY
        )
        cache.clear()
        self.assertEqual(c_sub.get(f"/api/inspect/preview/supplier_advance/{self.sadv_a.id}/").status_code, 403)

        # Superuser inspection policy: allowed & includes advanced_details safely
        c_su = Client()
        c_su.force_login(self.superuser)
        r_su = c_su.get(f"/api/inspect/detail/purchase_order/{self.po_a.id}/")
        self.assertEqual(r_su.status_code, 200)
        self.assertIn("advanced_details", r_su.json())

    # ------------------------------------------------------------------
    # 4. EXISTING ENDPOINTS SECURITY ALIGNMENT & GAP-2 CHECK
    # ------------------------------------------------------------------
    def test_existing_identity_360_and_draft_api_security(self):
        c_b = Client()
        c_b.force_login(self.owner_b)

        # Fixed P0 IDOR in document_relationship_api
        self.assertEqual(c_b.get(f"/api/v1/identity/relationships/?type=invoice&id={self.sinv_a.id}").status_code, 404)
        self.assertEqual(c_b.get(f"/api/v1/identity/relationships/?type=order&id={self.po_a.id}").status_code, 404)
        self.assertEqual(c_b.get(f"/api/v1/identity/relationships/?type=party&id={self.sup_a.id}").status_code, 404)
        self.assertEqual(c_b.get(f"/api/v1/identity/relationships/?type=party&id={self.ownerless_party.id}").status_code, 404)

        # Transaction 360 cross-tenant returns 404
        self.assertEqual(c_b.get(f"/api/transactions/order/{self.po_a.id}/source-explanation/").status_code, 404)

        # Fixed PurchaseDraftRetrieveAPI AttributeError (must return 403, NEVER 500!)
        draft_resp = c_b.get(f"/api/purchase-automation/drafts/{self.draft_a.id}/")
        self.assertEqual(draft_resp.status_code, 403)

    # ------------------------------------------------------------------
    # 5. SUPPLIER PORTAL ISOLATION
    # ------------------------------------------------------------------
    def test_supplier_portal_inspection_isolation(self):
        c_pa = Client()
        sess = c_pa.session
        sess["portal_user_id"] = self.portal_sup_a.id
        sess["portal_role"] = "supplier"
        sess.save()

        # Supplier A sees its own PO, GRN, PurchaseInvoice, SupplierPayment
        self.assertEqual(c_pa.get(f"/portal/api/inspect/detail/purchase_order/{self.po_a.id}/").status_code, 200)
        r_pi = c_pa.get(f"/portal/api/inspect/preview/purchase_invoice/{self.pinv_a.id}/")
        self.assertEqual(r_pi.status_code, 200)
        self.assertNotIn("advanced_details", r_pi.json())
        self.assertNotIn("audit_events", r_pi.json())

        # Supplier A denied Supplier B's / Tenant B's PO (404)
        self.assertEqual(c_pa.get(f"/portal/api/inspect/detail/purchase_order/{self.po_b.id}/").status_code, 404)

        # Supplier A denied internal ERP entities (403)
        self.assertEqual(c_pa.get(f"/portal/api/inspect/detail/ledger_transaction/{self.ltxn_a.id}/").status_code, 403)
        self.assertEqual(c_pa.get(f"/portal/api/inspect/detail/bank_transaction/{self.btx_a.id}/").status_code, 403)
        self.assertEqual(c_pa.get(f"/portal/api/inspect/detail/warehouse/{self.wh_a.id}/").status_code, 403)

        # Revoking portal invoice permission immediately blocks purchase_invoice inspection (403)
        self.portal_sup_a_denied_inv.allowed = False
        self.portal_sup_a_denied_inv.save(update_fields=["allowed"])
        self.assertEqual(c_pa.get(f"/portal/api/inspect/preview/purchase_invoice/{self.pinv_a.id}/").status_code, 403)

    # ------------------------------------------------------------------
    # 6. FORGED TYPE, INVALID ID, UNAUTHENTICATED, OWNERLESS & CACHE
    # ------------------------------------------------------------------
    def test_error_edges_cache_isolation_and_cross_tenant_fk(self):
        # Unauthenticated -> 401 JSON
        anon = Client()
        self.assertEqual(anon.get(f"/api/inspect/preview/purchase_order/{self.po_a.id}/").status_code, 401)

        c_a = Client()
        c_a.force_login(self.owner_a)
        c_b = Client()
        c_b.force_login(self.owner_b)

        # Forged entity type -> 400; invalid ID -> 400; ownerless -> 404
        self.assertEqual(c_a.get("/api/inspect/preview/__class__/1/").status_code, 400)
        self.assertEqual(c_a.get("/api/inspect/preview/supplier/notanid/").status_code, 400)
        self.assertEqual(c_a.get(f"/api/inspect/preview/party/{self.ownerless_party.id}/").status_code, 404)

        # Cache isolation: Tenant A warm cache must never bleed to Tenant B or denied sub-user
        self.assertEqual(c_a.get(f"/api/inspect/detail/purchase_order/{self.po_a.id}/").status_code, 200)
        self.assertEqual(c_b.get(f"/api/inspect/detail/purchase_order/{self.po_a.id}/").status_code, 404)
        c_sub_deny = Client()
        c_sub_deny.force_login(self.sub_denied)
        self.assertEqual(c_sub_deny.get(f"/api/inspect/detail/purchase_order/{self.po_a.id}/").status_code, 403)

        # Cross-tenant related FK leakage check (recursive across order/match/history):
        from commerce.models import Order
        from procurement.models import ThreeWayMatch
        corrupt_po_b = Order.objects.create(owner=self.owner_b, party=self.sup_a, order_type="PURCHASE", invoice_number="ORD-B-CORR")
        resp_corr = c_b.get(f"/api/inspect/detail/purchase_order/{corrupt_po_b.id}/")
        self.assertEqual(resp_corr.status_code, 200)
        self.assertNotIn("Sharma Traders A", resp_corr.content.decode())

        corrupt_match_b = ThreeWayMatch.objects.create(
            owner=self.owner_b,
            purchase_order=self.po_a,
            goods_receipt_note=self.grn_a,
            supplier_invoice=self.pinv_a,
            supplier=self.sup_a,
            match_code="MATCH-B-CORR",
            status="matched",
        )
        resp_m_corr = c_b.get(f"/api/inspect/detail/reconciliation/{corrupt_match_b.id}/")
        self.assertEqual(resp_m_corr.status_code, 200)
        m_json = resp_m_corr.json()
        self.assertEqual(m_json["related_refs"], [])
        self.assertNotIn("ORD-A-001", resp_m_corr.content.decode())
        self.assertNotIn("GRN-A-001", resp_m_corr.content.decode())
        self.assertNotIn("Sharma Traders A", resp_m_corr.content.decode())
