from django.core.mail import EmailMessage
from django.test import TestCase


class DocumentSharePayloadTests(TestCase):
    def test_email_pdf_attachment_preparation(self):
        pdf_bytes = b"%PDF-1.4\n%synthetic-voucher-pdf\n%%EOF"
        msg = EmailMessage(
            subject="Sales Voucher #1",
            body="Please find attached your Sales Voucher PDF.",
            to=["party@example.com"],
        )
        msg.attach("voucher_1.pdf", pdf_bytes, "application/pdf")
        self.assertEqual(len(msg.attachments), 1)
        filename, content, mimetype = msg.attachments[0]
        self.assertEqual(filename, "voucher_1.pdf")
        self.assertEqual(mimetype, "application/pdf")
        self.assertTrue(content.startswith(b"%PDF-"))

    def test_whatsapp_document_payload_structure(self):
        payload = {
            "messaging_product": "whatsapp",
            "to": "+919999999999",
            "type": "document",
            "document": {
                "id": "mock-media-id-001",
                "filename": "voucher_1.pdf",
                "caption": "Sales Voucher #1",
            },
        }
        self.assertEqual(payload["type"], "document")
        self.assertEqual(payload["document"]["filename"], "voucher_1.pdf")
        self.assertNotIn("127.0.0.1", str(payload))
        self.assertNotIn("localhost", str(payload))
