import io
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from pypdf import PdfReader

from commerce.models import Invoice, Order, OrderItem, Payment, Product, Quotation
from khataapp.models import Party
from ledger.models import ReturnNote


class Remaining8PDFUATTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            username="r8_owner", email="r8_owner@example.com", password="pw", is_staff=True, is_superuser=True
        )
        self.party = Party.objects.create(owner=self.owner, name="UAT Customer 55121", party_type="customer")
        self.product = Product.objects.create(
            owner=self.owner, name="UAT Product 55121", sku="SKU-55121", price=Decimal("150.00"), stock=50
        )
        self.order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        OrderItem.objects.create(order=self.order, product=self.product, qty=3, price=Decimal("150.00"))
        self.invoice = Invoice.objects.create(
            order=self.order, amount=Decimal("450.00")
        )
        self.cn = ReturnNote.objects.create(
            owner=self.owner, invoice=self.invoice, note_type="credit"
        )
        self.dn = ReturnNote.objects.create(
            owner=self.owner, invoice=self.invoice, note_type="debit"
        )
        self.payment = Payment.objects.create(
            invoice=self.invoice, amount=Decimal("450.00")
        )

    def test_invoice_and_notes_pdf_text_extraction(self):
        self.client.force_login(self.owner)
        for url, expected in [
            (reverse("commerce:invoice_print", args=[self.invoice.id]) + "?format=pdf", "UAT Customer 55121"),
            (reverse("commerce:return_note_print", args=[self.cn.id]) + "?format=pdf", "UAT Customer 55121"),
            (reverse("commerce:return_note_print", args=[self.dn.id]) + "?format=pdf", "UAT Customer 55121"),
            (reverse("commerce:sales_order_print", args=[self.order.id]) + "?format=pdf", "UAT Customer 55121"),
            (reverse("commerce:payment_receipt_print", args=[self.payment.id]) + "?format=pdf", "UAT Customer 55121"),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp["Content-Type"], "application/pdf")
            reader = PdfReader(io.BytesIO(resp.content))
            self.assertGreaterEqual(len(reader.pages), 1)
            txt = " ".join(p.extract_text() or "" for p in reader.pages)
            self.assertIn(expected, txt)

    def test_quotation_pdf_text_extraction(self):
        self.client.force_login(self.owner)
        quo = Quotation.objects.create(party=self.party, created_by=self.owner, quotation_number="UAT-QUO-55161")
        resp = self.client.get(reverse("commerce:quotation_print", args=[quo.id]) + "?format=pdf")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        reader = PdfReader(io.BytesIO(resp.content))
        self.assertGreaterEqual(len(reader.pages), 1)
        txt = " ".join(p.extract_text() or "" for p in reader.pages)
        self.assertIn("UAT Customer 55121", txt)

    def test_purchase_order_pdf_text_extraction(self):
        self.client.force_login(self.owner)
        supplier = Party.objects.create(owner=self.owner, name="UAT Supplier 55171", party_type="supplier")
        po = Order.objects.create(owner=self.owner, party=supplier, order_type="PURCHASE", status="confirmed")
        OrderItem.objects.create(order=po, product=self.product, qty=4, price=Decimal("100.00"))
        resp = self.client.get(reverse("commerce:purchase_order_print", args=[po.id]) + "?format=pdf")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        reader = PdfReader(io.BytesIO(resp.content))
        self.assertGreaterEqual(len(reader.pages), 1)
        txt = " ".join(p.extract_text() or "" for p in reader.pages)
        self.assertIn("UAT Supplier 55171", txt)

    def test_supplier_payment_receipt_pdf_text_extraction(self):
        from khataapp.models import SupplierPayment

        self.client.force_login(self.owner)
        supplier = Party.objects.create(owner=self.owner, name="UAT Supplier 55181", party_type="supplier")
        sp = SupplierPayment.objects.create(
            supplier=supplier, amount=Decimal("350.00"), payment_mode="bank_transfer"
        )
        resp = self.client.get(reverse("khataapp:supplier_payment_receipt", args=[sp.id]) + "?format=pdf")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        reader = PdfReader(io.BytesIO(resp.content))
        self.assertGreaterEqual(len(reader.pages), 1)
        txt = " ".join(p.extract_text() or "" for p in reader.pages)
        self.assertIn("UAT Supplier 55181", txt)

    def test_invoice_json_studio_template_two_line_items_html_and_pdf(self):
        from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate

        self.client.force_login(self.owner)
        p_alpha = Product.objects.create(owner=self.owner, name="UAT Product Alpha", sku="SKU-ALPHA", price=Decimal("100.00"), stock=50)
        p_beta = Product.objects.create(owner=self.owner, name="UAT Product Beta", sku="SKU-BETA", price=Decimal("150.00"), stock=50)
        order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        OrderItem.objects.create(order=order, product=p_alpha, qty=2, price=Decimal("100.00"))
        OrderItem.objects.create(order=order, product=p_beta, qty=3, price=Decimal("150.00"))
        inv = Invoice.objects.create(order=order, amount=Decimal("650.00"))

        tpl = PrintTemplate.objects.create(
            name="Studio JSON Invoice 56301",
            slug="studio-json-invoice-56301",
            document_type=PrintDocumentType.INVOICE,
            paper_size="A4",
            html_template="",
            json_config={
                "elements": [
                    {"type": "text", "text": "BILLENTRA-56301 | {{ party.name }}"},
                    {"type": "table", "striped": True},
                ]
            },
            created_by=self.owner,
            is_active=True,
        )
        UserPrintTemplate.objects.update_or_create(
            user=self.owner, document_type=PrintDocumentType.INVOICE, defaults={"template": tpl}
        )

        html_resp = self.client.get(reverse("commerce:invoice_print", args=[inv.id]))
        self.assertEqual(html_resp.status_code, 200)
        html_txt = html_resp.content.decode("utf-8")
        for expected in ["BILLENTRA-56301", "UAT Customer 55121", "UAT Product Alpha", "UAT Product Beta"]:
            self.assertIn(expected, html_txt)

        pdf_resp = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        reader = PdfReader(io.BytesIO(pdf_resp.content))
        pdf_txt = " ".join(p.extract_text() or "" for p in reader.pages)
        for expected in ["BILLENTRA-56301", "UAT Customer 55121", "UAT Product Alpha", "UAT Product Beta"]:
            self.assertIn(expected, pdf_txt)

    def test_designer_api_save_reload_and_invoice_pdf(self):
        import json

        self.client.force_login(self.owner)
        p_alpha = Product.objects.create(owner=self.owner, name="API Product Alpha", sku="SKU-API-A", price=Decimal("100.00"), stock=50)
        p_beta = Product.objects.create(owner=self.owner, name="API Product Beta", sku="SKU-API-B", price=Decimal("150.00"), stock=50)
        order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        OrderItem.objects.create(order=order, product=p_alpha, qty=2, price=Decimal("100.00"))
        OrderItem.objects.create(order=order, product=p_beta, qty=3, price=Decimal("150.00"))
        inv = Invoice.objects.create(order=order, amount=Decimal("650.00"))

        payload = {
            "name": "API Saved Invoice 56501",
            "slug": "api-saved-invoice-56501",
            "document_type": "invoice",
            "paper_size": "a4",
            "html_template": "<div>fallback</div>",
            "json_config": {
                "elements": [
                    {"type": "text", "text": "BILLENTRA-56501 | {{ party.name }}"},
                    {"type": "table", "striped": True},
                ]
            },
            "is_active": True,
        }
        save_resp = self.client.post(
            reverse("print-template-list"), data=json.dumps(payload), content_type="application/json"
        )
        self.assertIn(save_resp.status_code, (200, 201), save_resp.content)
        tpl_id = save_resp.json()["id"]

        # Reload via API
        reload_resp = self.client.get(reverse("print-template-detail", args=[tpl_id]))
        self.assertEqual(reload_resp.status_code, 200)
        self.assertEqual(reload_resp.json()["json_config"], payload["json_config"])

        # Assign via UserPrintTemplate API
        assign_resp = self.client.post(
            reverse("user-print-template-list"),
            data=json.dumps({"name": "API Assigned Invoice 56501", "document_type": "invoice", "template": tpl_id}),
            content_type="application/json",
        )
        self.assertIn(assign_resp.status_code, (200, 201), assign_resp.content)

        # Verify Invoice HTML & PDF use the API-saved template
        html_resp = self.client.get(reverse("commerce:invoice_print", args=[inv.id]))
        self.assertEqual(html_resp.status_code, 200)
        html_txt = html_resp.content.decode("utf-8")
        for expected in ["BILLENTRA-56501", "UAT Customer 55121", "API Product Alpha", "API Product Beta"]:
            self.assertIn(expected, html_txt)

        pdf_resp = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        reader = PdfReader(io.BytesIO(pdf_resp.content))
        pdf_txt = " ".join(p.extract_text() or "" for p in reader.pages)
        for expected in ["BILLENTRA-56501", "UAT Customer 55121", "API Product Alpha", "API Product Beta"]:
            self.assertIn(expected, pdf_txt)

    def test_ui_template_designer_save_reload_and_invoice_pdf(self):
        import json

        self.client.force_login(self.owner)
        p_alpha = Product.objects.create(owner=self.owner, name="UI Product Alpha", sku="SKU-UI-A", price=Decimal("100.00"), stock=50)
        p_beta = Product.objects.create(owner=self.owner, name="UI Product Beta", sku="SKU-UI-B", price=Decimal("150.00"), stock=50)
        order = Order.objects.create(owner=self.owner, party=self.party, status="confirmed")
        OrderItem.objects.create(order=order, product=p_alpha, qty=2, price=Decimal("100.00"))
        OrderItem.objects.create(order=order, product=p_beta, qty=3, price=Decimal("150.00"))
        inv = Invoice.objects.create(order=order, amount=Decimal("650.00"))

        payload = {
            "category": "invoice",
            "paper_size": "a4",
            "is_landscape": False,
            "elements": [
                {"type": "text", "text": "BILLENTRA-56801 | {{ party.name }}"},
                {"type": "table", "striped": True},
            ],
        }
        save_resp = self.client.post(
            "/settings/template-designer/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(save_resp.status_code, 200, save_resp.content)
        self.assertTrue(save_resp.json().get("ok"), save_resp.content)

        # Reload /settings/template-designer/ and confirm persisted
        reload_resp = self.client.get("/settings/template-designer/")
        self.assertEqual(reload_resp.status_code, 200)

        # Verify Invoice HTML & PDF use the Designer-saved template
        html_resp = self.client.get(reverse("commerce:invoice_print", args=[inv.id]))
        self.assertEqual(html_resp.status_code, 200)
        html_txt = html_resp.content.decode("utf-8")
        for expected in ["BILLENTRA-56801", "UAT Customer 55121", "UI Product Alpha", "UI Product Beta"]:
            self.assertIn(expected, html_txt)

        pdf_resp = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        reader = PdfReader(io.BytesIO(pdf_resp.content))
        pdf_txt = " ".join(p.extract_text() or "" for p in reader.pages)
        for expected in ["BILLENTRA-56801", "UAT Customer 55121", "UI Product Alpha", "UI Product Beta"]:
            self.assertIn(expected, pdf_txt)

    def test_default_modern_classic_template_data_binding(self):
        from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate

        self.client.force_login(self.owner)
        cust = Party.objects.create(owner=self.owner, name="UAT Customer 56110", party_type="customer")
        p_alpha = Product.objects.create(owner=self.owner, name="Product Alpha 56110", sku="SKU-56110-A", price=Decimal("100.00"), stock=50)
        p_beta = Product.objects.create(owner=self.owner, name="Product Beta 56110", sku="SKU-56110-B", price=Decimal("150.00"), stock=50)
        order = Order.objects.create(owner=self.owner, party=cust, status="confirmed")
        OrderItem.objects.create(order=order, product=p_alpha, qty=2, price=Decimal("100.00"))
        OrderItem.objects.create(order=order, product=p_beta, qty=3, price=Decimal("150.00"))
        inv = Invoice.objects.create(order=order, amount=Decimal("650.00"))

        # 1. Default (no UserPrintTemplate)
        UserPrintTemplate.objects.filter(user=self.owner, document_type=PrintDocumentType.INVOICE).delete()
        r_def = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
        self.assertEqual(r_def.status_code, 200)
        txt_def = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r_def.content)).pages)
        for exp in ["UAT Customer 56110", "Product Alpha 56110", "Product Beta 56110"]:
            self.assertIn(exp, txt_def)

        # 2. Modern & 3. Classic Ready-made templates
        for style, marker in [("modern", "MODERN-56110"), ("classic", "CLASSIC-56110")]:
            tpl = PrintTemplate.objects.create(
                name=f"{style.title()} Invoice 56110",
                slug=f"{style}-invoice-56110",
                document_type=PrintDocumentType.INVOICE,
                paper_size="a4",
                html_template=f"<div class='{style}'><h2>{marker}</h2><p>{{{{ party.name }}}}</p>{{% for it in items %}}<div>{{{{ it.product.name }}}} x {{{{ it.qty }}}} @ {{{{ it.price }}}}</div>{{% endfor %}}</div>",
                created_by=self.owner,
                is_active=True,
            )
            UserPrintTemplate.objects.update_or_create(
                user=self.owner, document_type=PrintDocumentType.INVOICE, defaults={"template": tpl}
            )
            r_pdf = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
            self.assertEqual(r_pdf.status_code, 200)
            txt = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r_pdf.content)).pages)
            for exp in [marker, "UAT Customer 56110", "Product Alpha 56110", "Product Beta 56110"]:
                self.assertIn(exp, txt)

    def test_invoice_financial_fields_default_modern_classic(self):
        from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate

        self.client.force_login(self.owner)
        cust = Party.objects.create(owner=self.owner, name="UAT Customer 56112", party_type="customer")
        p_alpha = Product.objects.create(owner=self.owner, name="Product Alpha 56112", sku="SKU-56112-A", price=Decimal("100.00"), stock=50)
        p_beta = Product.objects.create(owner=self.owner, name="Product Beta 56112", sku="SKU-56112-B", price=Decimal("150.00"), stock=50)
        order = Order.objects.create(owner=self.owner, party=cust, status="confirmed")
        OrderItem.objects.create(order=order, product=p_alpha, qty=2, price=Decimal("100.00"))
        OrderItem.objects.create(order=order, product=p_beta, qty=3, price=Decimal("150.00"))
        inv = Invoice.objects.create(order=order, amount=Decimal("650.00"))

        expected_values = ["UAT Customer 56112", "Product Alpha 56112", "Product Beta 56112", "100.00", "150.00", "200", "450", "650"]

        # 1. Default
        UserPrintTemplate.objects.filter(user=self.owner, document_type=PrintDocumentType.INVOICE).delete()
        r_def = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
        self.assertEqual(r_def.status_code, 200)
        txt_def = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r_def.content)).pages)
        for exp in expected_values:
            self.assertIn(exp, txt_def)

        # 2. Modern & 3. Classic
        for style, marker in [("modern", "MODERN-56112"), ("classic", "CLASSIC-56112")]:
            tpl = PrintTemplate.objects.create(
                name=f"{style.title()} Financial 56112",
                slug=f"{style}-financial-56112",
                document_type=PrintDocumentType.INVOICE,
                paper_size="a4",
                html_template=(
                    f"<div class='{style}'><h2>{marker}</h2><p>{{{{ party.name }}}}</p>"
                    "{% for it in items %}<div>{{ it.product.name }} | {{ it.qty }} | {{ it.price }} | {{ it.line_total }}</div>{% endfor %}"
                    "<p>Total: {{ total }}</p></div>"
                ),
                created_by=self.owner,
                is_active=True,
            )
            UserPrintTemplate.objects.update_or_create(
                user=self.owner, document_type=PrintDocumentType.INVOICE, defaults={"template": tpl}
            )
            r_pdf = self.client.get(reverse("commerce:invoice_print", args=[inv.id]) + "?format=pdf")
            self.assertEqual(r_pdf.status_code, 200)
            txt = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r_pdf.content)).pages)
            for exp in [marker] + expected_values:
                self.assertIn(exp, txt)
