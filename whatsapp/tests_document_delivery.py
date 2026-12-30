from django.db.models import ProtectedError
from django.test import TestCase

from core_settings.models import CompanySettings
from whatsapp.hub.document_sender import process_whatsapp_status_webhook
from whatsapp.models import WhatsAppDocumentDelivery


class WhatsAppDocumentDeliveryTests(TestCase):
    def setUp(self):
        self.comp_a = CompanySettings.objects.create(company_name="WA Alpha Co")
        self.delivery = WhatsAppDocumentDelivery.objects.create(
            wamid="wamid.db.1",
            company=self.comp_a,
            doc_type="voucher",
            doc_id=1,
            masked_recipient="******3210",
            status="sent",
        )

    def test_failed_to_delivered_and_duplicate_ignored(self):
        payload = {
            "entry": [{"changes": [{"value": {"statuses": [
                {"id": "wamid.db.1", "status": "failed", "timestamp": "1700000010", "errors": [{"code": 131026, "title": "Undeliverable"}]},
                {"id": "wamid.db.1", "status": "delivered", "timestamp": "1700000020"},
                {"id": "wamid.db.1", "status": "delivered", "timestamp": "1700000020"},
                {"id": "wamid.db.1", "status": "failed", "timestamp": "1700000030"},
                {"id": "wamid.unknown", "status": "delivered", "timestamp": "1700000040"},
            ]}}]}]
        }
        res = process_whatsapp_status_webhook(payload)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, "delivered")
        self.assertEqual(self.delivery.error_code, "131026")
        self.assertEqual(res[2]["ignored"], "duplicate")
        self.assertEqual(res[3]["ignored"], "delivered_or_read_cannot_fail")
        self.assertEqual(res[4]["ignored"], "unknown_wamid")
        self.assertFalse(WhatsAppDocumentDelivery.objects.filter(wamid="wamid.unknown").exists())

    def test_company_delete_protected(self):
        with self.assertRaises(ProtectedError):
            self.comp_a.delete()

    def test_db_persistence_after_cache_clear_and_http_webhook(self):
        import hashlib
        import hmac
        import json
        from django.core.cache import cache
        from django.test import override_settings
        from django.urls import reverse

        cache.clear()
        url = reverse("whatsapp:meta_whatsapp_webhook")
        secret = "e2e_secret"
        payload = json.dumps({
            "entry": [{"changes": [{"value": {"statuses": [
                {"id": "wamid.db.1", "status": "failed", "timestamp": "1700000100"},
                {"id": "wamid.db.1", "status": "read", "timestamp": "1700000200"},
                {"id": "wamid.db.1", "status": "failed", "timestamp": "1700000300"},
                {"id": "wamid.db.1", "status": "delivered", "timestamp": "1700000150"},
            ]}}]}]
        }).encode("utf-8")
        sig = "sha256=" + hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

        with override_settings(WHATSAPP_VERIFY_TOKEN="e2e_tok", WHATSAPP_APP_SECRET=secret):
            self.assertEqual(self.client.get(f"{url}?hub.mode=subscribe&hub.verify_token=e2e_tok&hub.challenge=OK").status_code, 200)
            self.assertEqual(self.client.get(f"{url}?hub.mode=subscribe&hub.verify_token=bad&hub.challenge=OK").status_code, 403)
            self.assertEqual(self.client.post(url, data=payload, content_type="application/json", HTTP_X_HUB_SIGNATURE_256="sha256=bad").status_code, 403)
            r_ok = self.client.post(url, data=payload, content_type="application/json", HTTP_X_HUB_SIGNATURE_256=sig)
            self.assertEqual(r_ok.status_code, 200)

        cache.clear()
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, "read")
        comp_b = CompanySettings.objects.create(company_name="WA Beta Co")
        self.assertFalse(WhatsAppDocumentDelivery.objects.filter(company=comp_b, wamid="wamid.db.1").exists())

    def test_company_scoped_delivery_status_endpoint(self):
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from accounts.models import UserProfile

        User = get_user_model()
        u_a = User.objects.create_user(username="wa_u_a", email="waua@example.com", password="Pass@12345", is_otp_verified=True)
        u_b = User.objects.create_user(username="wa_u_b", email="waub@example.com", password="Pass@12345", is_otp_verified=True)
        comp_b = CompanySettings.objects.create(company_name="WA Beta Status Co")
        UserProfile.objects.update_or_create(user=u_a, defaults={"company": self.comp_a})
        UserProfile.objects.update_or_create(user=u_b, defaults={"company": comp_b})

        url = reverse("whatsapp:document_delivery_status", args=["voucher", 1])
        self.client.force_login(u_a)
        r_a = self.client.get(url)
        self.assertEqual(r_a.status_code, 200)
        self.assertEqual(r_a.json()["status"], "sent")

        self.client.force_login(u_b)
        r_b = self.client.get(url)
        self.assertEqual(r_b.status_code, 200)
        self.assertFalse(r_b.json()["has_record"])
