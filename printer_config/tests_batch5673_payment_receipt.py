import io
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from pypdf import PdfReader

from commerce.models import Invoice, Order, Payment
from khataapp.models import Party


class PaymentReceiptDesignerPersistenceTests(TestCase):
    def test_payment_receipt_save_reload_and_actual_html_pdf(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="uat_5673", email="uat5673@example.com", password="Password@123")
        party = Party.objects.create(owner=u, name="UAT Party 5673", party_type="customer")
        order = Order.objects.create(
            owner=u,
            party=party,
            order_type="SALE",
            status="completed",
            discount_type="flat",
            discount_value=Decimal("3.00"),
            discount_amount=Decimal("3.00"),
        )
        inv = Invoice.objects.create(order=order, number="INV-5673-001", amount=Decimal("57.00"), status="paid")
        pay = Payment.objects.create(invoice=inv, amount=Decimal("57.00"), method="cash")

        c = Client()
        c.force_login(u)

        r_get0 = c.get("/settings/template-designer/?category=payment_receipt", HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_get0.status_code, 200)
        self.assertIn("payment_receipt", r_get0.content.decode("utf-8", errors="replace"))

        payload = {
            "category": "payment_receipt",
            "paper_size": "a4",
            "is_landscape": False,
            "elements": [
                {"id": "h1", "type": "heading", "text": "FINAL-PAYMENT-RECEIPT-5675", "fontSize": 18, "align": "center"},
                {"id": "t1", "type": "totals", "text": "Amount: {{ total_amount }}", "fontSize": 13, "align": "right"},
            ],
        }
        r_post = c.post(
            "/settings/template-designer/",
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_post.status_code, 200)
        d_post = json.loads(r_post.content.decode("utf-8"))
        self.assertTrue(d_post.get("ok"))
        from printer_config.models import PrintDocumentType, PrintTemplate
        from printer_config.services.document_resolver import DocumentTemplateResolver
        saved_tpl = PrintTemplate.objects.get(pk=d_post.get("template_id"))
        self.assertEqual(saved_tpl.document_type, PrintDocumentType.PAYMENT_RECEIPT)
        self.assertIn("FINAL-PAYMENT-RECEIPT-5675", json.dumps(saved_tpl.json_config))
        resolved = DocumentTemplateResolver.resolve(document_category=PrintDocumentType.PAYMENT_RECEIPT, user=u)
        self.assertEqual(resolved.id, saved_tpl.id)

        from django.urls import reverse
        receipt_url = reverse("ledger:receipt")
        r_html = c.get(f"{receipt_url}?reference_type=commerce.Payment&reference_id={pay.id}", HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_html.status_code, 200)
        self.assertIn("FINAL-PAYMENT-RECEIPT-5675", r_html.content.decode("utf-8", errors="replace"))

        r_pdf = c.get(f"{receipt_url}?reference_type=commerce.Payment&reference_id={pay.id}&format=pdf", HTTP_HOST="127.0.0.1:8080")
        self.assertEqual(r_pdf.status_code, 200)
        pdf_text = " ".join((" ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r_pdf.content)).pages)).split())
        self.assertIn("FINAL-PAYMENT-RECEIPT-5675", pdf_text)
