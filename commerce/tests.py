from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse

from commerce.models import Order, OrderItem, Product, SalesVoucher, Warehouse
from core.templatetags.enterprise_navigation import enterprise_navigation
from khataapp.models import Party


class SalesVoucherCreateViewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="user@example.com",
            password="pass12345",
            username="user",
            mobile="9999999999",
        )
        self.client.login(email="user@example.com", password="pass12345")
        # FeatureGateMiddleware blocks /commerce/sales/* behind the `commerce.orders` feature.
        # In production, users typically have an active plan/feature set via signup flows.
        # For unit tests, enable the required feature explicitly.
        from billing.models import FeatureRegistry, UserFeatureOverride
        from billing.services import sync_feature_registry

        sync_feature_registry()
        for feature_key, enabled in (("commerce.orders", True), ("inventory.barcode", False)):
            feature = FeatureRegistry.objects.get(key=feature_key)
            UserFeatureOverride.objects.update_or_create(
                user=self.user,
                feature=feature,
                defaults={
                    "is_enabled": enabled,
                    "note": "test override" if enabled else "barcode feature disabled for test",
                },
            )

    def test_get_order_linked_voucher_autofills_remaining_items(self):
        party = Party.objects.create(owner=self.user, name="Test Party", party_type="customer")
        warehouse = Warehouse.objects.create(name="Main")
        product = Product.objects.create(
            owner=self.user,
            name="Item A",
            price=Decimal("100.00"),
            stock=10,
            min_stock=0,
            sku="SKU-ITEM-A",
        )
        order = Order.objects.create(owner=self.user, party=party, warehouse=warehouse)

        # Remaining item (should appear in formset).
        remaining_item = OrderItem.objects.create(
            order=order,
            product=product,
            qty=5,
            price=Decimal("100.00"),
            invoiced_qty=Decimal("2.00"),
            warehouse=warehouse,
        )

        # Fully invoiced item (should be skipped by initial builder).
        OrderItem.objects.create(
            order=order,
            product=product,
            qty=1,
            price=Decimal("50.00"),
            invoiced_qty=Decimal("1.00"),
            warehouse=warehouse,
        )

        response = self.client.get(reverse("commerce:sales_voucher_create"), {"order_id": order.id})
        self.assertEqual(response.status_code, 200)

        formset = response.context["formset"]
        self.assertEqual(formset.total_form_count(), 1)

        form = formset.forms[0]
        self.assertEqual(int(form.initial["source_order_item"]), remaining_item.id)
        self.assertEqual(form.remaining_qty, Decimal("3.00"))

    def test_pending_sales_voucher_is_listed_with_approval_action(self):
        party = Party.objects.create(owner=self.user, name="Voucher Party", party_type="customer")
        order = Order.objects.create(
            owner=self.user,
            party=party,
            order_source="Manual",
            status="pending",
        )
        voucher = SalesVoucher.objects.create(
            order=order,
            party=party,
            total_amount=Decimal("200.00"),
        )

        response = self.client.get(reverse("commerce:voucher_list"))

        self.assertEqual(response.status_code, 200)
        self.assertIn(voucher, response.context["vouchers"])
        self.assertContains(response, f"#{voucher.invoice_no}")
        self.assertContains(
            response,
            reverse("commerce:sales_voucher_approve", kwargs={"invoice_no": voucher.invoice_no}),
        )
        self.assertContains(response, "Pending Approval")

    def test_sales_voucher_links_are_in_sidebar(self):
        self.user.is_staff = True
        request = RequestFactory().get("/")
        request.user = self.user

        navigation = enterprise_navigation({"request": request})
        sales_billing = next(category for category in navigation if category["label"] == "Sales & Billing")
        items = {item["label"]: item["url"] for item in sales_billing["items"]}

        self.assertEqual(items["Voucher Entry"], reverse("commerce:sales_voucher_quick_create"))
        self.assertEqual(items["Voucher List"], reverse("commerce:voucher_list"))

    def test_scanner_apis_require_barcode_plan_feature(self):
        response = self.client.get(reverse("commerce:voucher_barcode_lookup_api"), {"barcode": "SKU-1"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["ok"], False)

        settings_response = self.client.get(reverse("commerce:voucher_scanner_settings_api"))
        self.assertEqual(settings_response.status_code, 403)
        self.assertEqual(settings_response.json()["ok"], False)

    def test_scanner_controls_follow_barcode_plan_entitlement(self):
        entry_url = reverse("commerce:sales_voucher_quick_create")
        response = self.client.get(entry_url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="barcodeScannerInput"')
        self.assertContains(response, "not included in this account's plan")
        self.assertContains(response, 'data-mode="super_advanced"')

        from billing.models import FeatureRegistry, UserFeatureOverride

        barcode_feature = FeatureRegistry.objects.get(key="inventory.barcode")
        UserFeatureOverride.objects.update_or_create(
            user=self.user,
            feature=barcode_feature,
            defaults={"is_enabled": True, "note": "barcode feature test"},
        )
        response = self.client.get(entry_url)
        self.assertContains(response, 'data-scanner-enabled="true"')
        self.assertContains(response, 'id="barcodeScannerInput"')

    def test_add_order_scanner_mode_follows_barcode_plan_entitlement(self):
        entry_url = reverse("commerce:add_order")
        response = self.client.get(entry_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-barcode-enabled="false"')
        self.assertNotContains(response, 'id="barcodeScannerInput"')
        self.assertContains(response, "Barcode/SKU scanning is not enabled for this plan.")
        self.assertContains(response, 'data-mode="super_advanced"')

        from billing.models import FeatureRegistry, UserFeatureOverride

        barcode_feature = FeatureRegistry.objects.get(key="inventory.barcode")
        UserFeatureOverride.objects.update_or_create(
            user=self.user,
            feature=barcode_feature,
            defaults={"is_enabled": True, "note": "add-order barcode feature test"},
        )
        response = self.client.get(entry_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-barcode-enabled="true"')
        self.assertContains(response, 'id="barcodeScannerInput"')
        self.assertContains(response, 'data-mode="super_advanced"')

    def test_approving_sales_voucher_changes_only_voucher_approval(self):
        party = Party.objects.create(owner=self.user, name="Voucher Party", party_type="customer")
        order = Order.objects.create(
            owner=self.user,
            party=party,
            order_source="Manual",
            status="pending",
        )
        voucher = SalesVoucher.objects.create(order=order, party=party)
        approve_url = reverse(
            "commerce:sales_voucher_approve",
            kwargs={"invoice_no": voucher.invoice_no},
        )

        response = self.client.get(approve_url)
        self.assertEqual(response.status_code, 405)

        response = self.client.post(approve_url)

        self.assertRedirects(
            response,
            reverse("commerce:sales_voucher_detail", kwargs={"invoice_no": voucher.invoice_no}),
        )
        voucher.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(voucher.approval_status, SalesVoucher.ApprovalStatus.APPROVED)
        self.assertEqual(voucher.approved_by, self.user)
        self.assertIsNotNone(voucher.approved_at)
        self.assertEqual(order.status, "pending")
