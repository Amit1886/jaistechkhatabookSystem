from importlib import import_module
from types import SimpleNamespace
import uuid
from decimal import Decimal
from datetime import timedelta
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib import admin
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from commerce.models import Order, OrderItem, Product, Quotation, QuotationAuditLog, QuotationItem, Warehouse
from commerce.services.quotations import (
    QuotationConversionError,
    QuotationLine,
    convert_quotation_to_order,
    convert_quotation_to_order_now,
    transition_status,
)
from commerce.views import order_detail
from khataapp.models import Party


class QuotationOrderConversionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        suffix = uuid.uuid4().hex
        self.owner = User.objects.create_user(
            username=f"batchb-owner-{suffix}",
            email=f"batchb-owner-{suffix}@example.test",
            password="test-password",
        )
        self.other_owner = User.objects.create_user(
            username=f"batchb-other-{suffix}",
            email=f"batchb-other-{suffix}@example.test",
            password="test-password",
        )
        self.party = Party.objects.create(
            owner=self.owner,
            name="Batch B Party",
            party_type="customer",
            email="batchb-party@example.test",
            mobile="5550101000",
        )
        self.other_party = Party.objects.create(
            owner=self.other_owner,
            name="Other Batch B Party",
            party_type="customer",
        )
        self.warehouse = Warehouse.objects.create(name="Batch B Warehouse")
        self.product = Product.objects.create(
            owner=self.owner,
            name="Batch B Product",
            price=Decimal("25.00"),
            sku="BATCHB-PRODUCT-001",
            description="A source product description.",
            unit="kg",
        )
        self.other_product = Product.objects.create(
            owner=self.other_owner,
            name="Other Batch B Product",
            price=Decimal("30.00"),
            sku="BATCHB-PRODUCT-002",
        )
        self.quotation = Quotation.objects.create(
            party=self.party,
            created_by=self.owner,
            warehouse=self.warehouse,
            status=Quotation.Status.APPROVED,
            total_amount=Decimal("120.75"),
        )
        self.quote_item = QuotationItem.objects.create(
            quotation=self.quotation,
            product=self.product,
            warehouse=self.warehouse,
            qty=Decimal("2.50"),
            rate=Decimal("50.00"),
            tax=Decimal("5.00"),
            discount=Decimal("10.00"),
            total=Decimal("120.75"),
        )

    def test_conversion_copies_decimal_snapshot_and_is_independent(self):
        order = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
        )

        self.quotation.refresh_from_db()
        item = order.items.get()
        self.assertEqual(order.quotation_id, self.quotation.id)
        self.assertEqual(order.owner_id, self.owner.id)
        self.assertEqual(item.qty, Decimal("2.50"))
        self.assertEqual(item.product_id, self.product.id)
        self.assertEqual(item.tax_percent, Decimal("5.00"))
        self.assertEqual(item.source_quotation_item_id, self.quote_item.id)
        self.assertEqual(item.source_product_name, "Batch B Product")
        self.assertEqual(item.source_description, "A source product description.")
        self.assertEqual(item.source_unit, "kg")
        self.assertEqual(item.source_discount_amount, Decimal("10.00"))
        self.assertEqual(item.source_tax_percent, Decimal("5.00"))
        self.assertEqual(item.discount_amount, Decimal("10.00"))
        self.assertEqual(item.source_line_total, Decimal("120.75"))
        self.assertEqual(order.discount_amount, Decimal("10.00"))
        self.assertEqual(order.tax_amount, Decimal("5.75"))
        self.assertEqual(order.tax_percent, Decimal("0.00"))
        self.assertEqual(order.total_amount(), Decimal("120.75"))
        self.assertEqual(self.quotation.status, Quotation.Status.CONVERTED)
        self.assertIsNotNone(self.quotation.converted_at)
        self.assertEqual(self.quotation.converted_by_id, self.owner.id)
        conversion_audit = self.quotation.audit_logs.get(action="convert")
        self.assertEqual(conversion_audit.from_status, Quotation.Status.APPROVED)
        self.assertEqual(conversion_audit.to_status, Quotation.Status.CONVERTED)
        self.assertEqual(conversion_audit.performed_by_id, self.owner.id)
        self.assertIsNotNone(conversion_audit.performed_at)

        item.qty = Decimal("3.00")
        item.save()
        self.quote_item.refresh_from_db()
        self.assertEqual(self.quote_item.qty, Decimal("2.50"))

    def test_duplicate_conversion_returns_original_order(self):
        first = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
        )
        second = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
        )

        self.assertEqual(first.id, second.id)
        self.assertEqual(Order.objects.filter(quotation=self.quotation).count(), 1)
        self.assertEqual(OrderItem.objects.filter(order=first).count(), 1)
        item = first.items.get()
        item.qty = Decimal("3.00")
        item.save()
        retry = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
            lines=[],
            order_notes="must not update",
        )
        item.refresh_from_db()
        first.refresh_from_db()
        self.assertEqual(retry.id, first.id)
        self.assertEqual(item.qty, Decimal("3.00"))
        self.assertNotEqual(first.notes, "must not update")

    def test_cross_tenant_conversion_is_rejected(self):
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.other_owner,
                actor=self.other_owner,
            )

        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.APPROVED)
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())

    def test_cross_tenant_actor_is_rejected(self):
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.other_owner,
            )
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())

    def test_cross_tenant_party_and_product_are_rejected(self):
        mismatched_party_quotation = Quotation.objects.create(
            party=self.other_party,
            created_by=self.owner,
            status=Quotation.Status.APPROVED,
        )
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=mismatched_party_quotation.id,
                owner=self.owner,
                actor=self.owner,
            )

        QuotationItem.objects.create(
            quotation=self.quotation,
            product=self.other_product,
            qty=Decimal("1.00"),
            rate=Decimal("10.00"),
            tax=Decimal("0.00"),
            discount=Decimal("0.00"),
            total=Decimal("10.00"),
        )
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
            )
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())

    def test_subuser_requires_tenant_and_order_permission(self):
        User = get_user_model()
        suffix = uuid.uuid4().hex
        subuser = User.objects.create_user(
            username=f"batchb-subuser-{suffix}",
            email=f"batchb-subuser-{suffix}@example.test",
            password="test-password",
            parent=self.owner,
            primary_role="staff",
            permissions_json={},
        )
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=subuser,
            )

        subuser.permissions_json = {"create_order": True}
        subuser.save(update_fields=["permissions_json"])
        order = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=subuser,
        )
        self.assertEqual(order.owner_id, self.owner.id)
        self.assertEqual(self.quotation.__class__.objects.get(pk=self.quotation.pk).converted_by_id, subuser.id)

    def test_global_warehouse_is_allowed_and_unknown_warehouse_rejected(self):
        order = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
        )
        self.assertEqual(order.warehouse_id, self.warehouse.id)
        self.assertEqual(order.items.get().warehouse_id, self.warehouse.id)

        another_quote = Quotation.objects.create(
            party=self.party,
            created_by=self.owner,
            status=Quotation.Status.APPROVED,
        )
        QuotationItem.objects.create(
            quotation=another_quote,
            product=self.product,
            qty=Decimal("1.00"),
            rate=Decimal("10.00"),
            total=Decimal("10.00"),
        )
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=another_quote.id,
                owner=self.owner,
                actor=self.owner,
                order_warehouse_id=999999,
            )

    def test_expired_rejected_and_draft_quotations_are_rejected(self):
        self.quotation.valid_till = timezone.localdate() - timedelta(days=1)
        self.quotation.save(update_fields=["valid_till"])
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
            )

        self.quotation.valid_till = None
        self.quotation.status = Quotation.Status.SENT
        self.quotation.save(update_fields=["valid_till", "status"])
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
            )

        self.quotation.valid_till = None
        self.quotation.status = Quotation.Status.REJECTED
        self.quotation.save(update_fields=["valid_till", "status"])
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
            )

        self.quotation.status = Quotation.Status.DRAFT
        self.quotation.save(update_fields=["status"])
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
            )

    def test_sent_quotation_can_be_approved_directly_with_audit(self):
        self.quotation.status = Quotation.Status.SENT
        self.quotation.save(update_fields=["status"])
        self.client.force_login(self.owner)

        detail_url = reverse("commerce:quotation_detail", args=[self.quotation.id])
        approve_url = reverse("commerce:quotation_action", args=[self.quotation.id, "approve"])
        detail_response = self.client.get(detail_url)
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "Approve internally")
        self.assertContains(detail_response, "customer acceptance is not recorded")
        self.assertContains(detail_response, "return confirm")

        get_response = self.client.get(approve_url)
        self.assertEqual(get_response.status_code, 405)
        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.SENT)

        response = self.client.post(approve_url)
        self.assertRedirects(response, detail_url)
        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.APPROVED)
        approval_audit = self.quotation.audit_logs.get(action="approve")
        self.assertEqual(approval_audit.from_status, Quotation.Status.SENT)
        self.assertEqual(approval_audit.to_status, Quotation.Status.APPROVED)
        self.assertEqual(approval_audit.performed_by_id, self.owner.id)
        self.assertIsNotNone(approval_audit.performed_at)

        detail_response = self.client.get(detail_url)
        self.assertContains(detail_response, "Convert to Order")

    def test_quotation_reject_requires_post_owner_and_records_audit(self):
        self.quotation.status = Quotation.Status.SENT
        self.quotation.save(update_fields=["status"])
        reject_url = reverse("commerce:quotation_action", args=[self.quotation.id, "reject"])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reject_url).status_code, 405)

        User = get_user_model()
        suffix = uuid.uuid4().hex
        subuser = User.objects.create_user(
            username=f"batchb-approval-subuser-{suffix}",
            email=f"batchb-approval-subuser-{suffix}@example.test",
            password="test-password",
            parent=self.owner,
            primary_role="staff",
            permissions_json={"create_order": True},
        )
        self.client.force_login(subuser)
        self.assertEqual(self.client.post(reject_url).status_code, 403)
        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.SENT)
        self.assertFalse(self.quotation.audit_logs.filter(action="reject").exists())

        self.client.force_login(self.owner)
        response = self.client.post(reject_url)
        self.assertRedirects(response, reverse("commerce:quotation_detail", args=[self.quotation.id]))
        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.REJECTED)
        rejection_audit = self.quotation.audit_logs.get(action="reject")
        self.assertEqual(rejection_audit.from_status, Quotation.Status.SENT)
        self.assertEqual(rejection_audit.to_status, Quotation.Status.REJECTED)
        self.assertEqual(rejection_audit.performed_by_id, self.owner.id)
        self.assertIsNotNone(rejection_audit.performed_at)

    def test_create_and_approve_does_not_fabricate_approval(self):
        self.client.force_login(self.owner)
        quotation_count = Quotation.objects.count()

        response = self.client.post(
            reverse("commerce:quotation_create"),
            {"submit_action": "approve"},
        )

        self.assertRedirects(response, reverse("commerce:quotation_create"))
        self.assertEqual(Quotation.objects.count(), quotation_count)
        self.assertFalse(QuotationAuditLog.objects.filter(action="approve").exists())

    def test_status_service_rejects_non_owner_actor(self):
        self.quotation.status = Quotation.Status.SENT
        self.quotation.save(update_fields=["status"])

        with self.assertRaises(QuotationConversionError):
            transition_status(
                quotation_id=self.quotation.id,
                to_status=Quotation.Status.APPROVED,
                performed_by=self.other_owner,
                action="approve",
            )

        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.SENT)
        self.assertFalse(self.quotation.audit_logs.filter(action="approve").exists())

    def test_fractional_quantity_is_preserved(self):
        order = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
        )
        self.assertEqual(order.items.get().qty, Decimal("2.50"))

    def test_conversion_requires_each_quotation_item_exactly_once(self):
        edited_line = QuotationLine(
            product_id=self.product.id,
            qty=Decimal("2.50"),
            rate=Decimal("50.00"),
            tax_percent=Decimal("5.00"),
            discount_amount=Decimal("10.00"),
            warehouse_id=self.warehouse.id,
        )
        with self.assertRaises(QuotationConversionError):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
                lines=[edited_line],
            )
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())

        source_line = QuotationLine(
            product_id=self.product.id,
            qty=Decimal("2.50"),
            rate=Decimal("50.00"),
            tax_percent=Decimal("5.00"),
            discount_amount=Decimal("10.00"),
            warehouse_id=self.warehouse.id,
            source_quotation_item_id=self.quote_item.id,
        )
        with self.assertRaisesRegex(QuotationConversionError, "multiple order lines"):
            convert_quotation_to_order(
                quotation_id=self.quotation.id,
                owner=self.owner,
                actor=self.owner,
                lines=[source_line, source_line],
            )
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())

    def test_subuser_interactive_conversion_opens_tenant_order(self):
        User = get_user_model()
        suffix = uuid.uuid4().hex
        subuser = User.objects.create_user(
            username=f"batchb-ui-subuser-{suffix}",
            email=f"batchb-ui-subuser-{suffix}@example.test",
            password="test-password",
            parent=self.owner,
            primary_role="staff",
            permissions_json={"create_order": True},
        )
        self.client.force_login(subuser)
        response = self.client.post(
            reverse("commerce:add_order"),
            {
                "quotation_id": str(self.quotation.id),
                "party": str(self.party.id),
                "order_type": "sale",
                "product[]": [str(self.product.id)],
                "qty[]": ["2.50"],
                "price[]": ["50.00"],
                "discount_percent[]": ["0"],
                "discount_amount[]": ["10.00"],
                "source_quotation_item_id[]": [str(self.quote_item.id)],
                "gst_enabled": "on",
                "gst_rate": "5.00",
            },
        )

        order = Order.objects.get(quotation=self.quotation)
        expected_url = reverse("commerce:order_detail", kwargs={"pk": order.id})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, expected_url)
        request = RequestFactory().get(expected_url)
        request.user = subuser
        with (
            patch("commerce.views.render", return_value=HttpResponse()),
            patch("bank_import.transaction_lineage.TransactionLineageService.get_lineage_for_order", return_value={}),
        ):
            self.assertEqual(order_detail(request, order.id).status_code, 200)

    def test_all_items_keep_individual_tax_discount_and_totals(self):
        second_product = Product.objects.create(
            owner=self.owner,
            name="Batch B Second Product",
            price=Decimal("20.00"),
            sku=f"BATCHB-SECOND-{uuid.uuid4().hex[:12]}",
            unit="box",
        )
        second_item = QuotationItem.objects.create(
            quotation=self.quotation,
            product=second_product,
            qty=Decimal("3.25"),
            rate=Decimal("20.00"),
            tax=Decimal("18.00"),
            discount=Decimal("5.00"),
            total=Decimal("70.80"),
        )
        self.quotation.total_amount = Decimal("191.55")
        self.quotation.save(update_fields=["total_amount"])
        order = convert_quotation_to_order(
            quotation_id=self.quotation.id,
            owner=self.owner,
            actor=self.owner,
        )

        self.assertEqual(order.items.count(), 2)
        converted_second = order.items.get(source_quotation_item_id=second_item.id)
        self.assertEqual(converted_second.qty, Decimal("3.25"))
        self.assertEqual(converted_second.tax_percent, Decimal("18.00"))
        self.assertEqual(converted_second.discount_amount, Decimal("5.00"))
        self.assertEqual(converted_second.source_line_total, Decimal("70.80"))
        self.assertEqual(order.discount_amount, Decimal("15.00"))
        self.assertEqual(order.tax_amount, Decimal("16.55"))
        self.assertEqual(order.total_amount(), Decimal("191.55"))
        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.total_amount, Decimal("191.55"))

    def test_failed_conversion_rolls_back_all_writes(self):
        with patch(
            "commerce.services.quotations.OrderItem.objects.create",
            side_effect=RuntimeError("forced conversion failure"),
        ):
            with self.assertRaises(RuntimeError):
                convert_quotation_to_order(
                    quotation_id=self.quotation.id,
                    owner=self.owner,
                    actor=self.owner,
                )

        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.status, Quotation.Status.APPROVED)
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())
        self.assertFalse(self.quotation.audit_logs.filter(action="convert").exists())

    def test_standalone_order_creation_still_works(self):
        order = Order.objects.create(
            owner=self.owner,
            party=self.party,
            warehouse=self.warehouse,
            order_type="SALE",
            status="pending",
            order_source="Manual",
        )
        item = OrderItem.objects.create(
            order=order,
            product=self.product,
            qty=Decimal("1.50"),
            price=Decimal("25.00"),
            tax_percent=Decimal("5.00"),
            warehouse=self.warehouse,
        )

        self.assertIsNone(order.quotation_id)
        self.assertEqual(item.qty, Decimal("1.50"))

    def test_manual_order_post_stays_on_standalone_path(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("commerce:add_order"),
            {
                "party": str(self.party.id),
                "order_type": "sale",
                "product[]": [str(self.product.id)],
                "qty[]": ["2"],
                "price[]": ["25.00"],
                "discount_percent[]": ["0"],
                "discount_amount[]": ["0"],
                "gst_enabled": "on",
                "gst_rate": "5.00",
            },
        )

        order = Order.objects.get(quotation__isnull=True, owner=self.owner)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("commerce:order_list"))
        self.assertEqual(order.order_source, "Manual")
        self.assertEqual(order.items.get().qty, Decimal("2.00"))
        self.assertEqual(order.tax_percent, Decimal("5.00"))

    def test_database_constraint_rejects_duplicate_quotation_orders(self):
        Order.objects.create(
            owner=self.owner,
            party=self.party,
            quotation=self.quotation,
            order_type="SALE",
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Order.objects.create(
                    owner=self.owner,
                    party=self.party,
                    quotation=self.quotation,
                    order_type="SALE",
                )

    def test_migration_preflight_aborts_when_duplicate_links_exist(self):
        migration = import_module("commerce.migrations.0031_orderitem_source_description_and_more")
        duplicate_query = Mock()
        duplicate_query.exclude.return_value = duplicate_query
        duplicate_query.values.return_value = duplicate_query
        duplicate_query.annotate.return_value = duplicate_query
        duplicate_query.filter.return_value = duplicate_query
        duplicate_query.order_by.return_value = [{"quotation_id": 321, "order_count": 2}]
        historical_order = SimpleNamespace(
            objects=SimpleNamespace(using=Mock(return_value=duplicate_query))
        )
        apps = SimpleNamespace(get_model=Mock(return_value=historical_order))
        schema_editor = SimpleNamespace(connection=SimpleNamespace(alias="isolated"))

        with self.assertRaisesRegex(RuntimeError, r"quotation_id=321 \(2 orders\)"):
            migration.check_no_duplicate_quotation_orders(apps, schema_editor)

    def test_admin_wrapper_uses_canonical_conversion(self):
        order = convert_quotation_to_order_now(
            quotation_id=self.quotation.id,
            performed_by=self.owner,
        )
        self.assertEqual(order.quotation_id, self.quotation.id)
        self.assertEqual(order.items.count(), self.quotation.items.count())

    def test_conversion_form_locks_source_item_and_shows_original_metadata(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("commerce:add_order"),
            {"quotation_id": self.quotation.id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'name="source_quotation_item_id[]" value="{self.quote_item.id}"')
        self.assertContains(response, 'aria-readonly="true"')
        self.assertContains(response, 'disabled aria-disabled="true"')
        self.assertContains(response, "A source product description.")
        self.assertContains(response, "Unit:")
        self.assertContains(response, "kg")
        self.assertContains(response, "5.00%")
        self.assertContains(response, 'name="discount_amount[]" value="10.00"')
        self.assertContains(response, "Save &amp; Skip Print/Share")

    @patch("core_settings.middleware.user_has_feature", return_value=True)
    def test_skip_action_saves_once_with_edited_source_values_and_detail_links(self, _user_has_feature):
        self.client.force_login(self.owner)
        payload = {
            "quotation_id": str(self.quotation.id),
            "party": str(self.party.id),
            "order_type": "sale",
            "product[]": [str(self.product.id)],
            "qty[]": ["3.25"],
            "price[]": ["40.00"],
            "discount_percent[]": ["0"],
            "discount_amount[]": ["12.50"],
            "source_quotation_item_id[]": [str(self.quote_item.id)],
            "skip_print_share": "1",
        }

        response = self.client.post(reverse("commerce:add_order"), payload)
        order = Order.objects.get(quotation=self.quotation)
        item = order.items.get()
        self.assertRedirects(response, reverse("commerce:order_detail", args=[order.id]))
        self.assertEqual(item.qty, Decimal("3.25"))
        self.assertEqual(item.price, Decimal("40.00"))
        self.assertEqual(item.discount_amount, Decimal("12.50"))
        self.assertEqual(item.source_quotation_item_id, self.quote_item.id)

        duplicate_response = self.client.post(reverse("commerce:add_order"), payload)
        self.assertRedirects(duplicate_response, reverse("commerce:order_detail", args=[order.id]))
        self.assertEqual(Order.objects.filter(quotation=self.quotation).count(), 1)

        detail = self.client.get(reverse("commerce:order_detail", args=[order.id]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Source quotation")
        self.assertContains(detail, reverse("commerce:quotation_detail", args=[self.quotation.id]))
        self.assertContains(detail, "Share WhatsApp")
        self.assertContains(detail, "Share Email")
        self.assertContains(detail, "Share SMS")
        self.assertContains(detail, "Print")

        self.quote_item.refresh_from_db()
        self.assertEqual(self.quote_item.qty, Decimal("2.50"))
        self.assertEqual(self.quote_item.rate, Decimal("50.00"))
        self.assertEqual(self.quote_item.discount, Decimal("10.00"))

    def test_invalid_source_line_removal_or_replacement_renders_retry_form(self):
        self.client.force_login(self.owner)
        base_payload = {
            "quotation_id": str(self.quotation.id),
            "party": str(self.party.id),
            "order_type": "sale",
            "qty[]": ["2.50"],
            "price[]": ["50.00"],
            "discount_percent[]": ["0"],
            "discount_amount[]": ["10.00"],
        }
        removal_response = self.client.post(
            reverse("commerce:add_order"),
            {**base_payload, "product[]": [str(self.product.id)], "source_quotation_item_id[]": [""]},
        )
        self.assertEqual(removal_response.status_code, 400)
        self.assertContains(removal_response, "Every quotation item must be included", status_code=400)
        self.assertContains(removal_response, f'value="{self.quote_item.id}"', status_code=400)
        self.assertContains(removal_response, 'value="2.50"', status_code=400)

        replacement_response = self.client.post(
            reverse("commerce:add_order"),
            {
                **base_payload,
                "product[]": [str(self.other_product.id)],
                "source_quotation_item_id[]": [str(self.quote_item.id)],
            },
        )
        self.assertEqual(replacement_response.status_code, 400)
        self.assertContains(
            replacement_response,
            "cannot be linked to a different product",
            status_code=400,
        )
        self.assertContains(replacement_response, f'value="{self.quote_item.id}"', status_code=400)
        self.assertContains(replacement_response, self.product.name, status_code=400)
        self.assertFalse(Order.objects.filter(quotation=self.quotation).exists())

    def test_quotation_detail_renders_print_share_and_conversion_status(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("commerce:quotation_detail", args=[self.quotation.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Approved")
        self.assertContains(response, "Convert to Order")
        self.assertContains(response, "Share WhatsApp")
        self.assertContains(response, "Share Email")
        self.assertContains(response, "Share SMS")
        self.assertContains(response, "Print")

    def test_quotation_print_preview_uses_actual_quotation_line_fields(self):
        self.client.force_login(self.owner)
        with patch(
            "printer_config.services.document_resolver.DocumentTemplateResolver.resolve",
            return_value=None,
        ):
            response = self.client.get(
                reverse("commerce:quotation_print", args=[self.quotation.id])
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.quotation.quotation_number)
        self.assertContains(response, "A source product description.")
        self.assertContains(response, "kg")
        self.assertContains(response, "2.50")
        self.assertContains(response, "50.00")
        self.assertContains(response, "10.00")
        self.assertContains(response, "5.00%")
        self.assertContains(response, "120.75")

    def test_admin_quotation_and_order_querysets_are_tenant_scoped(self):
        other_quotation = Quotation.objects.create(
            party=self.other_party,
            created_by=self.other_owner,
            status=Quotation.Status.APPROVED,
        )
        other_order = Order.objects.create(
            owner=self.other_owner,
            party=self.other_party,
            quotation=other_quotation,
            order_type="SALE",
        )
        request = RequestFactory().get("/admin/")
        request.user = self.owner

        quotation_admin = admin.site._registry[Quotation]
        order_admin = admin.site._registry[Order]
        self.assertFalse(order_admin.has_view_permission(request))
        quotation_ids = set(quotation_admin.get_queryset(request).values_list("id", flat=True))
        order_ids = set(order_admin.get_queryset(request).values_list("id", flat=True))
        order_party_options = set(
            order_admin.formfield_for_foreignkey(Order._meta.get_field("party"), request)
            .queryset.values_list("id", flat=True)
        )
        quotation_party_options = set(
            quotation_admin.formfield_for_foreignkey(Quotation._meta.get_field("party"), request)
            .queryset.values_list("id", flat=True)
        )
        quotation_item_inline_class = quotation_admin.inlines[0]
        quotation_item_inline = quotation_item_inline_class(Quotation, admin.site)
        product_options = set(
            quotation_item_inline.formfield_for_foreignkey(
                QuotationItem._meta.get_field("product"), request
            ).queryset.values_list("id", flat=True)
        )
        audit_inline = quotation_admin.inlines[1](Quotation, admin.site)
        self.assertFalse(audit_inline.has_add_permission(request, self.quotation))
        self.assertFalse(audit_inline.has_change_permission(request, self.quotation))
        self.assertFalse(audit_inline.has_delete_permission(request, self.quotation))

        self.assertIn(self.quotation.id, quotation_ids)
        self.assertNotIn(other_quotation.id, quotation_ids)
        self.assertNotIn(other_order.id, order_ids)
        self.assertEqual(order_party_options, {self.party.id})
        self.assertEqual(quotation_party_options, {self.party.id})
        self.assertEqual(product_options, {self.product.id})
        self.assertEqual(
            admin.site._registry[OrderItem]
            .get_queryset(request)
            .filter(order__owner=self.other_owner)
            .count(),
            0,
        )
