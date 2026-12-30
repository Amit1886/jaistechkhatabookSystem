from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase

from commerce.models import DeliveryChallan, Order, OrderItem, Product, TransportReceipt
from khataapp.models import Party
from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate
from printer_config.services.document_resolver import (
    DocumentContextBuilder,
    DocumentTemplateRenderer,
    DocumentTemplateResolver,
)


class RealDocumentTemplateDataUATTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="uat556_owner", email="uat556_owner@example.com", password="pw")
        self.other = User.objects.create_user(username="uat556_other", email="uat556_other@example.com", password="pw")
        self.party = Party.objects.create(owner=self.owner, name="UAT Customer Alpha", party_type="customer")
        self.product = Product.objects.create(owner=self.owner, name="UAT Product 55601", sku="SKU-55601", price=Decimal("150.00"), stock=50)
        self.order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        OrderItem.objects.create(order=self.order, product=self.product, qty=3, price=Decimal("150.00"))
        self.challan = DeliveryChallan.objects.create(
            owner=self.owner, challan_number="UAT-DC-55601", party=self.party, sales_order=self.order
        )
        self.tr = TransportReceipt.objects.create(
            owner=self.owner, receipt_number="UAT-TR-55601", challan=self.challan, party=self.party, transporter_name="UAT Express"
        )

    def test_json_only_and_html_template_switching_preserves_real_data(self):
        for doc_type, obj, expected_num in [
            (PrintDocumentType.DELIVERY_CHALLAN, self.challan, "UAT-DC-55601"),
            (PrintDocumentType.TRANSPORT_RECEIPT, self.tr, "UAT-TR-55601"),
        ]:
            json_tpl = PrintTemplate.objects.create(
                name=f"JSON {doc_type}",
                slug=f"json-{doc_type}",
                document_type=doc_type,
                paper_size="A4",
                html_template="",
                json_config={
                    "elements": [
                        {"type": "text", "text": f"UAT-JSON-55601 | {expected_num} | UAT Customer Alpha"}
                    ]
                },
                created_by=self.owner,
                is_active=True,
            )
            html_tpl = PrintTemplate.objects.create(
                name=f"HTML {doc_type}",
                slug=f"html-{doc_type}",
                document_type=doc_type,
                paper_size="A4",
                html_template=f"<div>UAT-HTML-55601 | {expected_num} | {{{{ party.name }}}}</div>",
                created_by=self.owner,
                is_active=True,
            )

            # Assign JSON-only template
            upt, _ = UserPrintTemplate.objects.update_or_create(
                user=self.owner, document_type=doc_type, defaults={"template": json_tpl}
            )
            resolved = DocumentTemplateResolver.resolve(document_category=doc_type, user=self.owner)
            self.assertEqual(resolved.id, json_tpl.id)
            ctx = DocumentContextBuilder.build(document_category=doc_type, document_obj=obj, party=self.party)
            rendered_json = DocumentTemplateRenderer.render(
                template_obj=resolved, fallback_template="commerce/invoice_print.html", context=ctx
            )
            self.assertIn("UAT-JSON-55601", rendered_json)
            self.assertIn(expected_num, rendered_json)

            # Switch to HTML template
            upt.template = html_tpl
            upt.save()
            resolved2 = DocumentTemplateResolver.resolve(document_category=doc_type, user=self.owner)
            self.assertEqual(resolved2.id, html_tpl.id)
            rendered_html = DocumentTemplateRenderer.render(
                template_obj=resolved2, fallback_template="commerce/invoice_print.html", context=ctx
            )
            self.assertIn("UAT-HTML-55601", rendered_html)
            self.assertIn("UAT Customer Alpha", rendered_html)

            # Cross-tenant isolation: other user does not resolve owner's private assignment
            other_resolved = DocumentTemplateResolver.resolve(document_category=doc_type, user=self.other)
            self.assertNotEqual(getattr(other_resolved, "id", None), json_tpl.id)
