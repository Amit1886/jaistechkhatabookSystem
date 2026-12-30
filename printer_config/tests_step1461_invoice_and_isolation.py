from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from commerce.models import Invoice, Order, OrderItem, Party, Payment, Product
from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate
from printer_config.services.document_resolver import (
    DocumentTemplateRenderer,
    DocumentTemplateResolver,
)


class InvoiceRealDataAndCategoryIsolationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="step1461_u1", email="step1461_u1@example.com", password="StrongPassword!1"
        )
        self.other_user = User.objects.create_user(
            username="step1461_u2", email="step1461_u2@example.com", password="StrongPassword!1"
        )
        self.client = Client()
        self.client.force_login(self.user)

    def test_invoice_print_renders_real_data_and_blocks_other_tenant(self):
        tpl = PrintTemplate.objects.create(
            name="Invoice Real Data 1461",
            slug="inv-real-1461",
            document_type=PrintDocumentType.INVOICE,
            html_template=(
                "<html><body>"
                "<div>NUM:{{ document_number }}</div>"
                "<div>CUST:{{ customer.name }}</div>"
                "<div>PARTY:{{ party.name }}</div>"
                "<div>TOTAL:{{ totals.total }}</div>"
                "<table><thead><tr><th>S No</th><th>Item</th></tr></thead><tbody>"
                "{% for item in items %}<tr><td>{{ forloop.counter }}</td><td>ITEM:{{ item.product.name }}|{{ item.qty }}|{{ item.price }}</td></tr>{% endfor %}"
                "</tbody></table>"
                "{% for tx in transactions %}<div>TX:{{ tx.amount }}</div>{% endfor %}"
                "</body></html>"
            ),
            is_active=True,
        )
        UserPrintTemplate.objects.create(
            user=self.user,
            document_type=PrintDocumentType.INVOICE,
            template=tpl,
            is_default=True,
        )

        party = Party.objects.create(owner=self.user, name="Acme Real Customer 1461")
        product = Product.objects.create(owner=self.user, name="Widget Real 1461", price=Decimal("250.00"))
        product2 = Product.objects.create(owner=self.user, name="Widget Second 1462", sku="SKU-1462-2", price=Decimal("100.00"))
        order = Order.objects.create(owner=self.user, party=party)
        OrderItem.objects.create(order=order, product=product, qty=3, price=Decimal("250.00"))
        OrderItem.objects.create(order=order, product=product2, qty=1, price=Decimal("100.00"))
        invoice = Invoice.objects.create(order=order, number="INV-REAL-1461")
        Payment.objects.create(invoice=invoice, amount=Decimal("750.00"))

        resp = self.client.get(f"/commerce/invoices/{invoice.id}/print/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("NUM:INV-REAL-1461", html)
        self.assertIn("CUST:Acme Real Customer 1461", html)
        self.assertIn("PARTY:Acme Real Customer 1461", html)
        self.assertIn("<th>S No</th>", html)
        self.assertIn("<tr><td>1</td><td>ITEM:Widget Real 1461|3|250.00</td></tr>", html)
        self.assertIn("<tr><td>2</td><td>ITEM:Widget Second 1462|1|100.00</td></tr>", html)
        self.assertIn("TX:750.00", html)

        other_client = Client()
        other_client.force_login(self.other_user)
        resp_other = other_client.get(f"/commerce/invoices/{invoice.id}/print/")
        self.assertEqual(resp_other.status_code, 404)

    def test_category_isolation_across_nine_categories(self):
        categories = [choice[0] for choice in PrintDocumentType.choices[:9]]
        created = {}
        for cat in categories:
            tpl = PrintTemplate.objects.create(
                name=f"Tpl {cat} 1461",
                slug=f"tpl-{cat}-1461",
                document_type=cat,
                html_template=f"<div>CAT:{cat}</div>",
                is_active=True,
            )
            created[cat] = tpl
            UserPrintTemplate.objects.create(
                user=self.user,
                document_type=cat,
                template=tpl,
                is_default=True,
            )

        for cat in categories:
            resolved = DocumentTemplateResolver.resolve(document_category=cat, user=self.user)
            self.assertIsNotNone(resolved)
            self.assertEqual(resolved.id, created[cat].id)
            self.assertEqual(resolved.document_type, cat)

        other_cat = categories[1] if categories[1] != PrintDocumentType.INVOICE else categories[0]
        rendered_mismatch = DocumentTemplateRenderer.render(
            template_obj=created[PrintDocumentType.INVOICE],
            fallback_template="commerce/invoice_print.html",
            context={"document_category": other_cat},
        )
        self.assertNotIn("CAT:invoice", rendered_mismatch)
