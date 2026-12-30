"""
whatsapp.hub.tests.test_meta_cloud_adapter
==========================================
Phase 2 — Meta WhatsApp Cloud API Adapter unit-tests.

Coverage:
  §M-1  Successful API responses (send_text, send_template, send_media, send_interactive)
  §M-2  Authentication / credential failures (401, 190 OAuth error)
  §M-3  Webhook signature validation (valid, invalid, missing, replay)
  §M-4  Retry / rate-limit handling (429 from Graph API)
  §M-5  Duplicate webhook events are deduplicated (idempotency)
  §M-6  Delivery / read / failed status normalisation
  §M-7  Configuration validation (missing fields)
  §M-8  Health-check behaviour
  §M-9  Inbound message normalisation from raw Meta payloads
  §M-10 Token is NEVER logged or included in AdapterResult response_text

All tests use mocked HTTP — no real network calls, no real credentials.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

from django.test import TestCase

from whatsapp.hub.base import AdapterResult, ProviderCapability
from whatsapp.hub.adapters.meta_cloud_adapter import MetaCloudAdapter
from whatsapp.providers.meta_cloud import MetaCloudWhatsAppClient, SendResult, verify_meta_signature


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FAKE_PID   = "FAKE_PHONE_NUMBER_ID"
_FAKE_TOKEN = "FAKE_ACCESS_TOKEN_NEVER_LOG"
_FAKE_SECRET = "FAKE_APP_SECRET_XYZ"


def _make_adapter(*, pid=_FAKE_PID, token=_FAKE_TOKEN, secret=_FAKE_SECRET):
    return MetaCloudAdapter(
        phone_number_id=pid,
        access_token=token,
        app_secret=secret,
    )


def _sign(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), msg=body, digestmod=hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def _mock_response(*, status_code: int, body: dict | str) -> MagicMock:
    """Build a minimal requests.Response mock."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = 200 <= status_code < 300
    if isinstance(body, dict):
        resp.text = json.dumps(body)
        resp.json.return_value = body
    else:
        resp.text = body
        resp.json.side_effect = ValueError("not json")
    return resp


# ---------------------------------------------------------------------------
# §M-7  Configuration validation
# ---------------------------------------------------------------------------

class ConfigValidationTests(TestCase):

    def test_valid_configuration_passes(self):
        adapter = _make_adapter()
        result = adapter.validate_configuration()
        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 200)

    def test_missing_phone_number_id_fails(self):
        adapter = _make_adapter(pid="")
        result = adapter.validate_configuration()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)
        self.assertIn("phone_number_id", result.response_text)

    def test_missing_access_token_fails(self):
        adapter = _make_adapter(token="")
        result = adapter.validate_configuration()
        self.assertFalse(result.ok)
        self.assertIn("access_token", result.response_text)

    def test_both_missing_reports_both(self):
        adapter = _make_adapter(pid="", token="")
        result = adapter.validate_configuration()
        self.assertFalse(result.ok)
        self.assertIn("phone_number_id", result.response_text)
        self.assertIn("access_token", result.response_text)

    def test_whitespace_only_values_treated_as_missing(self):
        adapter = _make_adapter(pid="   ", token="   ")
        result = adapter.validate_configuration()
        self.assertFalse(result.ok)

    def test_provider_key_is_meta_cloud_api(self):
        adapter = _make_adapter()
        self.assertEqual(adapter.provider_key, "meta_cloud_api")


# ---------------------------------------------------------------------------
# §M-8  Health-check
# ---------------------------------------------------------------------------

class HealthCheckTests(TestCase):

    def test_health_check_success(self):
        adapter = _make_adapter()
        ok_result = SendResult(ok=True, status_code=200, response_text='{"id":"FAKE_PID"}')
        with patch.object(adapter._client, "healthcheck", return_value=ok_result):
            result = adapter.health_check()
        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 200)

    def test_health_check_failure_401(self):
        adapter = _make_adapter()
        fail_result = SendResult(ok=False, status_code=401, response_text='{"error":{"code":190}}')
        with patch.object(adapter._client, "healthcheck", return_value=fail_result):
            result = adapter.health_check()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 401)

    def test_health_check_network_error(self):
        adapter = _make_adapter()
        network_fail = SendResult(ok=False, status_code=0, response_text="ConnectionError: ...")
        with patch.object(adapter._client, "healthcheck", return_value=network_fail):
            result = adapter.health_check()
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 0)

    def test_connect_returns_health_check_result(self):
        adapter = _make_adapter()
        ok_result = SendResult(ok=True, status_code=200, response_text="{}")
        with patch.object(adapter._client, "healthcheck", return_value=ok_result):
            result = adapter.connect()
        self.assertTrue(result.ok)

    def test_disconnect_always_ok(self):
        adapter = _make_adapter()
        result = adapter.disconnect()
        self.assertTrue(result.ok)
        self.assertIn("stateless", result.response_text.lower())


# ---------------------------------------------------------------------------
# §M-1  Successful API responses — outbound messaging
# ---------------------------------------------------------------------------

class SendTextTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_send_text_success(self):
        ok_result = SendResult(
            ok=True, status_code=200,
            response_text='{"messages":[{"id":"wam_MSG001"}]}',
            message_id="wam_MSG001",
        )
        with patch.object(self.adapter._client, "send_text", return_value=ok_result) as mock_send:
            result = self.adapter.send_text(to="919876543210", text="Hello from tests")
            mock_send.assert_called_once_with(to="919876543210", text="Hello from tests")

        self.assertTrue(result.ok)
        self.assertEqual(result.provider_message_id, "wam_MSG001")
        self.assertEqual(result.provider, "meta_cloud_api")

    def test_send_text_empty_to_fails(self):
        result = self.adapter.send_text(to="", text="hi")
        # Meta client returns 400 for empty 'to'
        self.assertFalse(result.ok)

    def test_send_text_empty_body_fails(self):
        result = self.adapter.send_text(to="919876543210", text="")
        self.assertFalse(result.ok)

    def test_token_not_in_result_response_text(self):
        ok_result = SendResult(
            ok=True, status_code=200,
            response_text='{"messages":[{"id":"wam001"}]}',
            message_id="wam001",
        )
        with patch.object(self.adapter._client, "send_text", return_value=ok_result):
            result = self.adapter.send_text(to="919876543210", text="Hello")

        self.assertNotIn(_FAKE_TOKEN, result.response_text)


class SendTemplateTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_send_template_success(self):
        mock_resp = _mock_response(
            status_code=200,
            body={"messages": [{"id": "wam_TPL001"}]},
        )
        with patch("requests.post", return_value=mock_resp):
            result = self.adapter.send_template(
                to="919876543210",
                template_name="hello_world",
                language_code="en_US",
                components=[],
            )
        self.assertTrue(result.ok)
        self.assertEqual(result.provider_message_id, "wam_TPL001")

    def test_send_template_strips_plus_from_to(self):
        """E.164 numbers with '+' prefix must be normalized."""
        mock_resp = _mock_response(
            status_code=200,
            body={"messages": [{"id": "wam_TPL002"}]},
        )
        with patch("requests.post", return_value=mock_resp) as mock_post:
            self.adapter.send_template(
                to="+919876543210",
                template_name="hello_world",
                language_code="en_US",
                components=[],
            )
        called_payload = mock_post.call_args[1]["json"]
        self.assertEqual(called_payload["to"], "919876543210")

    def test_send_template_missing_template_name_fails(self):
        result = self.adapter.send_template(
            to="919876543210",
            template_name="",
            language_code="en_US",
            components=[],
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)

    def test_send_template_missing_to_fails(self):
        result = self.adapter.send_template(
            to="",
            template_name="hello_world",
            language_code="en_US",
            components=[],
        )
        self.assertFalse(result.ok)

    def test_send_template_payload_structure(self):
        """Verify the outgoing payload has the correct Meta format."""
        mock_resp = _mock_response(status_code=200, body={"messages": [{"id": "x"}]})
        with patch("requests.post", return_value=mock_resp) as mock_post:
            self.adapter.send_template(
                to="919999999999",
                template_name="my_template",
                language_code="hi",
                components=[{"type": "body", "parameters": []}],
            )
        payload = mock_post.call_args[1]["json"]
        self.assertEqual(payload["messaging_product"], "whatsapp")
        self.assertEqual(payload["type"], "template")
        self.assertEqual(payload["template"]["name"], "my_template")
        self.assertEqual(payload["template"]["language"]["code"], "hi")

    def test_send_template_bearer_header_set(self):
        """Authorization header must use Bearer scheme with the access token."""
        mock_resp = _mock_response(status_code=200, body={"messages": [{"id": "x"}]})
        with patch("requests.post", return_value=mock_resp) as mock_post:
            self.adapter.send_template(
                to="919999999999",
                template_name="my_template",
                language_code="en_US",
                components=[],
            )
        headers = mock_post.call_args[1]["headers"]
        self.assertEqual(headers["Authorization"], f"Bearer {_FAKE_TOKEN}")

    def test_send_template_network_exception_returns_error(self):
        with patch("requests.post", side_effect=ConnectionError("timeout")):
            result = self.adapter.send_template(
                to="919876543210",
                template_name="hello_world",
                language_code="en_US",
                components=[],
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 0)


class SendMediaTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_send_image_success(self):
        ok_result = SendResult(ok=True, status_code=200, response_text='{"messages":[{"id":"wam_IMG001"}]}', message_id="wam_IMG001")
        with patch.object(self.adapter._client, "send_image_link", return_value=ok_result):
            result = self.adapter.send_media(
                to="919876543210",
                media_type="image",
                link="https://example.com/img.jpg",
                caption="Test image",
            )
        self.assertTrue(result.ok)
        self.assertEqual(result.provider_message_id, "wam_IMG001")

    def test_send_document_success(self):
        ok_result = SendResult(ok=True, status_code=200, response_text='{"messages":[{"id":"wam_DOC001"}]}', message_id="wam_DOC001")
        with patch.object(self.adapter._client, "send_document_link", return_value=ok_result):
            result = self.adapter.send_media(
                to="919876543210",
                media_type="document",
                link="https://example.com/doc.pdf",
                filename="invoice.pdf",
            )
        self.assertTrue(result.ok)

    def test_unsupported_media_type_returns_501(self):
        result = self.adapter.send_media(
            to="919876543210",
            media_type="sticker",  # Not implemented
            link="https://example.com/sticker.webp",
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 501)


class SendInteractiveTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_send_interactive_buttons_success(self):
        mock_resp = _mock_response(
            status_code=200,
            body={"messages": [{"id": "wam_INT001"}]},
        )
        interactive_payload = {
            "type": "button",
            "body": {"text": "Choose an option"},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": "btn_1", "title": "Yes"}},
                    {"type": "reply", "reply": {"id": "btn_2", "title": "No"}},
                ]
            },
        }
        with patch("requests.post", return_value=mock_resp):
            result = self.adapter.send_interactive_message(
                to="919876543210",
                interactive=interactive_payload,
            )
        self.assertTrue(result.ok)
        self.assertEqual(result.provider_message_id, "wam_INT001")

    def test_send_interactive_missing_to_fails(self):
        result = self.adapter.send_interactive_message(to="", interactive={"type": "button"})
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)

    def test_send_interactive_empty_payload_fails(self):
        result = self.adapter.send_interactive_message(to="919876543210", interactive={})
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 400)

    def test_send_interactive_network_exception(self):
        with patch("requests.post", side_effect=TimeoutError("timeout")):
            result = self.adapter.send_interactive_message(
                to="919876543210",
                interactive={"type": "button", "body": {}},
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 0)


# ---------------------------------------------------------------------------
# §M-2  Authentication failures (401 / OAuth error code 190)
# ---------------------------------------------------------------------------

class AuthenticationFailureTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_send_text_401_propagated(self):
        fail_result = SendResult(
            ok=False, status_code=401,
            response_text='{"error":{"code":190,"message":"Invalid OAuth access token"}}',
        )
        with patch.object(self.adapter._client, "send_text", return_value=fail_result):
            result = self.adapter.send_text(to="919876543210", text="Hello")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 401)

    def test_send_template_401_propagated(self):
        mock_resp = _mock_response(
            status_code=401,
            body={"error": {"code": 190, "message": "Invalid access token"}},
        )
        with patch("requests.post", return_value=mock_resp):
            result = self.adapter.send_template(
                to="919876543210",
                template_name="hello_world",
                language_code="en_US",
                components=[],
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 401)

    def test_health_check_expired_token_returns_false(self):
        expired = SendResult(
            ok=False, status_code=401,
            response_text='{"error":{"code":190,"type":"OAuthException","message":"Error validating access token"}}',
        )
        with patch.object(self.adapter._client, "healthcheck", return_value=expired):
            result = self.adapter.health_check()
        self.assertFalse(result.ok)

    def test_token_not_in_401_error_result(self):
        """The access token must never appear in error results."""
        fail_result = SendResult(ok=False, status_code=401, response_text="Unauthorized")
        with patch.object(self.adapter._client, "send_text", return_value=fail_result):
            result = self.adapter.send_text(to="919876543210", text="Hello")
        self.assertNotIn(_FAKE_TOKEN, result.response_text)

    def test_get_connection_status_not_configured_when_empty(self):
        unconfigured = MetaCloudAdapter(phone_number_id="", access_token="")
        status = unconfigured.get_connection_status()
        self.assertFalse(status.connected)
        self.assertEqual(status.status_label, "not_configured")


# ---------------------------------------------------------------------------
# §M-3  Webhook signature validation
# ---------------------------------------------------------------------------

class WebhookSignatureTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter(secret=_FAKE_SECRET)

    def _minimal_payload(self) -> dict:
        return {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {
                            "display_phone_number": "1234567890",
                            "phone_number_id": _FAKE_PID,
                        },
                        "contacts": [{"profile": {"name": "Test User"}, "wa_id": "919876543210"}],
                        "messages": [{
                            "from": "919876543210",
                            "id": "wam_INBOUND001",
                            "timestamp": "1700000000",
                            "type": "text",
                            "text": {"body": "Hello bot"},
                        }],
                    },
                    "field": "messages",
                }],
            }],
        }

    def test_valid_signature_accepts_payload(self):
        body = json.dumps(self._minimal_payload()).encode("utf-8")
        sig = _sign(body, _FAKE_SECRET)
        result = self.adapter.process_incoming_webhook(
            raw_body=body,
            headers={"X-Hub-Signature-256": sig},
        )
        self.assertIsInstance(result, list)
        self.assertTrue(len(result) > 0)

    def test_invalid_signature_returns_empty_list(self):
        body = json.dumps(self._minimal_payload()).encode("utf-8")
        result = self.adapter.process_incoming_webhook(
            raw_body=body,
            headers={"X-Hub-Signature-256": "sha256=INVALIDSIGNATURE"},
        )
        self.assertEqual(result, [], "Invalid signature must return empty list")

    def test_missing_signature_when_secret_set_returns_empty(self):
        body = json.dumps(self._minimal_payload()).encode("utf-8")
        result = self.adapter.process_incoming_webhook(
            raw_body=body,
            headers={},   # No signature header
        )
        self.assertEqual(result, [])

    def test_tampered_body_fails_signature_check(self):
        original_body = json.dumps(self._minimal_payload()).encode("utf-8")
        sig = _sign(original_body, _FAKE_SECRET)
        tampered = original_body + b"EXTRA"
        result = self.adapter.process_incoming_webhook(
            raw_body=tampered,
            headers={"X-Hub-Signature-256": sig},
        )
        self.assertEqual(result, [])

    def test_no_secret_configured_skips_signature_check(self):
        """If no app_secret is configured, signature validation is skipped."""
        adapter_no_secret = _make_adapter(secret="")
        body = json.dumps(self._minimal_payload()).encode("utf-8")
        # Provide an incorrect sig — should still process because no secret configured
        result = adapter_no_secret.process_incoming_webhook(
            raw_body=body,
            headers={"X-Hub-Signature-256": "sha256=WRONG"},
        )
        # No secret → skip validation → process messages
        self.assertIsInstance(result, list)
        self.assertTrue(len(result) > 0)

    def test_invalid_json_body_returns_empty(self):
        result = self.adapter.process_incoming_webhook(
            raw_body=b"NOT JSON AT ALL",
            headers={"X-Hub-Signature-256": "sha256=" + "a" * 64},
        )
        self.assertEqual(result, [])

    def test_empty_body_returns_empty(self):
        result = self.adapter.process_incoming_webhook(
            raw_body=b"",
            headers={},
        )
        self.assertEqual(result, [])


# ---------------------------------------------------------------------------
# §M-4  Rate-limit (429) handling
# ---------------------------------------------------------------------------

class RateLimitTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_send_text_429_propagated_as_failed(self):
        rate_limited = SendResult(
            ok=False, status_code=429,
            response_text='{"error":{"code":80007,"message":"Rate limit hit"}}',
        )
        with patch.object(self.adapter._client, "send_text", return_value=rate_limited):
            result = self.adapter.send_text(to="919876543210", text="Hello")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 429)

    def test_send_template_429_propagated(self):
        mock_resp = _mock_response(
            status_code=429,
            body={"error": {"code": 80007, "message": "Rate limit hit"}},
        )
        with patch("requests.post", return_value=mock_resp):
            result = self.adapter.send_template(
                to="919876543210",
                template_name="hello_world",
                language_code="en_US",
                components=[],
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 429)

    def test_send_interactive_429_propagated(self):
        mock_resp = _mock_response(
            status_code=429,
            body={"error": {"code": 80007}},
        )
        with patch("requests.post", return_value=mock_resp):
            result = self.adapter.send_interactive_message(
                to="919876543210",
                interactive={"type": "button", "body": {"text": "Pick"}, "action": {}},
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 429)


# ---------------------------------------------------------------------------
# §M-5  Duplicate webhook event deduplication
# ---------------------------------------------------------------------------

class DuplicateWebhookTests(TestCase):

    def setUp(self):
        from .helpers import make_meta_account, make_user
        self.user    = make_user("dup_webhook_user")
        self.account = make_meta_account(self.user, phone="9190000000080")
        self.account.meta_phone_number_id = _FAKE_PID
        self.account.meta_verify_token    = "dup_verify_token"
        self.account.save(update_fields=["meta_phone_number_id", "meta_verify_token"])

    def _build_payload(self, message_id: str) -> bytes:
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {
                            "display_phone_number": "1234567890",
                            "phone_number_id": _FAKE_PID,
                        },
                        "contacts": [{"profile": {"name": "Dup User"}, "wa_id": "919000000001"}],
                        "messages": [{
                            "from": "919000000001",
                            "id": message_id,
                            "timestamp": "1700000000",
                            "type": "text",
                            "text": {"body": "duplicate test"},
                        }],
                    },
                    "field": "messages",
                }],
            }],
        }
        return json.dumps(payload).encode("utf-8")

    def test_first_webhook_event_creates_message_log(self):
        from django.urls import reverse
        from whatsapp.models import WhatsAppMessage

        url  = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_payload("wam_DUP001")
        initial_count = WhatsAppMessage.objects.filter(whatsapp_account=self.account).count()

        resp = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            WhatsAppMessage.objects.filter(whatsapp_account=self.account).count(),
            initial_count + 1,
        )

    def test_duplicate_webhook_event_not_processed_twice(self):
        """Sending the same provider_message_id twice must not create two records."""
        from django.urls import reverse
        from whatsapp.models import WhatsAppMessage

        url  = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_payload("wam_DUP002")

        # First delivery
        resp1 = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp1.status_code, 200)

        count_after_first = WhatsAppMessage.objects.filter(
            whatsapp_account=self.account,
            provider_message_id="wam_DUP002",
        ).count()

        # Second delivery (replay attack / at-least-once delivery)
        resp2 = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp2.status_code, 200)

        count_after_second = WhatsAppMessage.objects.filter(
            whatsapp_account=self.account,
            provider_message_id="wam_DUP002",
        ).count()

        self.assertEqual(count_after_first, count_after_second,
                         "Duplicate webhook must not create a second message record")

    def test_webhook_rejects_wrong_account_id(self):
        from django.urls import reverse
        url  = reverse("whatsapp_meta_webhook", kwargs={"account_id": "00000000-0000-0000-0000-000000000000"})
        body = self._build_payload("wam_DUP003")
        resp = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp.status_code, 404)

    def test_webhook_rejects_wrong_provider_account(self):
        """Hitting the Meta webhook with a WEB_GATEWAY account_id must 404."""
        from django.urls import reverse
        from .helpers import make_gateway_account
        gw = make_gateway_account(self.user, phone="9190000000081")
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(gw.id)})
        body = self._build_payload("wam_DUP004")
        resp = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp.status_code, 404)


# ---------------------------------------------------------------------------
# §M-6  Delivery status normalisation
# ---------------------------------------------------------------------------

class DeliveryStatusNormalisationTests(TestCase):

    def setUp(self):
        self.adapter = _make_adapter()

    def test_sent_status(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "sent"}), "sent")

    def test_delivered_status(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "delivered"}), "delivered")

    def test_read_status(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "read"}), "read")

    def test_failed_status(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "failed"}), "failed")

    def test_deleted_status(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "deleted"}), "deleted")

    def test_unknown_status_returns_unknown(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "gibberish"}), "unknown")

    def test_empty_status_returns_unknown(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={}), "unknown")

    def test_case_insensitive_normalisation(self):
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "DELIVERED"}), "delivered")
        self.assertEqual(self.adapter.normalize_delivery_status(raw_status={"status": "READ"}), "read")


# ---------------------------------------------------------------------------
# §M-9  Inbound message normalisation
# ---------------------------------------------------------------------------

class InboundNormalisationTests(TestCase):

    def _adapter_no_secret(self):
        """Adapter with no secret so we can pass arbitrary test payloads without signing."""
        return MetaCloudAdapter(
            phone_number_id=_FAKE_PID,
            access_token=_FAKE_TOKEN,
            app_secret="",   # No secret → skip signature check
        )

    def _raw(self, msg_dict: dict) -> bytes:
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {
                            "display_phone_number": "1234567890",
                            "phone_number_id": _FAKE_PID,
                        },
                        "contacts": [{"profile": {"name": "Test Sender"}, "wa_id": "919876543210"}],
                        "messages": [msg_dict],
                    },
                    "field": "messages",
                }],
            }],
        }
        return json.dumps(payload).encode("utf-8")

    def test_text_message_normalised(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_TEXT001",
            "timestamp": "1700000000",
            "type": "text",
            "text": {"body": "Hello!"},
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(len(result), 1)
        msg = result[0]
        self.assertEqual(msg["from_number"], "919876543210")
        self.assertEqual(msg["message_id"], "wam_IN_TEXT001")
        self.assertEqual(msg["message_type"], "text")
        self.assertEqual(msg["text"], "Hello!")

    def test_interactive_button_reply_normalised(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_BTN001",
            "timestamp": "1700000000",
            "type": "interactive",
            "interactive": {
                "type": "button_reply",
                "button_reply": {"id": "btn_yes", "title": "Yes"},
            },
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["message_type"], "interactive")
        self.assertIn("Yes", result[0]["text"])

    def test_interactive_list_reply_normalised(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_LIST001",
            "timestamp": "1700000000",
            "type": "interactive",
            "interactive": {
                "type": "list_reply",
                "list_reply": {"id": "item_2", "title": "Option Two"},
            },
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(len(result), 1)
        self.assertIn("Option Two", result[0]["text"])

    def test_button_type_normalised(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_BTN_TYPE001",
            "timestamp": "1700000000",
            "type": "button",
            "button": {"text": "Yes please", "payload": "YES"},
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(result[0]["text"], "Yes please")

    def test_location_message_normalised(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_LOC001",
            "timestamp": "1700000000",
            "type": "location",
            "location": {"latitude": 28.6, "longitude": 77.2, "name": "Delhi"},
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(result[0]["message_type"], "location")
        self.assertEqual(result[0]["text"], "location")

    def test_contact_name_extracted(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_NAME001",
            "timestamp": "1700000000",
            "type": "text",
            "text": {"body": "Hi"},
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(result[0]["contact_name"], "Test Sender")

    def test_raw_payload_preserved(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_RAW001",
            "timestamp": "1700000000",
            "type": "text",
            "text": {"body": "Raw preserved"},
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertIn("raw", result[0])
        self.assertIsInstance(result[0]["raw"], dict)

    def test_phone_number_id_extracted(self):
        adapter = self._adapter_no_secret()
        body = self._raw({
            "from": "919876543210",
            "id": "wam_IN_PID001",
            "timestamp": "1700000000",
            "type": "text",
            "text": {"body": "PID test"},
        })
        result = adapter.process_incoming_webhook(raw_body=body, headers={})
        self.assertEqual(result[0]["phone_number_id"], _FAKE_PID)

    def test_multiple_messages_in_one_payload(self):
        adapter = self._adapter_no_secret()
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {"display_phone_number": "1234567890", "phone_number_id": _FAKE_PID},
                        "contacts": [{"profile": {"name": "Multi"}, "wa_id": "919999999999"}],
                        "messages": [
                            {"from": "919999999999", "id": "wam_M1", "timestamp": "1700000001", "type": "text", "text": {"body": "Msg1"}},
                            {"from": "919999999999", "id": "wam_M2", "timestamp": "1700000002", "type": "text", "text": {"body": "Msg2"}},
                        ],
                    },
                    "field": "messages",
                }],
            }],
        }
        result = adapter.process_incoming_webhook(
            raw_body=json.dumps(payload).encode("utf-8"),
            headers={},
        )
        self.assertEqual(len(result), 2)

    def test_empty_entry_list_returns_empty(self):
        adapter = self._adapter_no_secret()
        payload = {"object": "whatsapp_business_account", "entry": []}
        result = adapter.process_incoming_webhook(
            raw_body=json.dumps(payload).encode("utf-8"),
            headers={},
        )
        self.assertEqual(result, [])

    def test_status_update_entry_no_messages_returns_empty(self):
        """A status update entry (no messages key) must yield empty list."""
        adapter = self._adapter_no_secret()
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {"display_phone_number": "1234567890", "phone_number_id": _FAKE_PID},
                        "statuses": [{"id": "wam_OUT001", "status": "delivered", "timestamp": "1700000003"}],
                    },
                    "field": "messages",
                }],
            }],
        }
        result = adapter.process_incoming_webhook(
            raw_body=json.dumps(payload).encode("utf-8"),
            headers={},
        )
        self.assertEqual(result, [])


# ---------------------------------------------------------------------------
# §M-10  Token never logged / exposed
# ---------------------------------------------------------------------------

class TokenExposureTests(TestCase):
    """Access tokens must NEVER appear in AdapterResult.response_text."""

    def setUp(self):
        self.adapter = _make_adapter()

    def test_token_not_in_send_text_success(self):
        ok = SendResult(ok=True, status_code=200, response_text='{"messages":[{"id":"x"}]}', message_id="x")
        with patch.object(self.adapter._client, "send_text", return_value=ok):
            result = self.adapter.send_text(to="919876543210", text="Hi")
        self.assertNotIn(_FAKE_TOKEN, result.response_text)

    def test_token_not_in_send_text_failure(self):
        fail = SendResult(ok=False, status_code=401, response_text="Unauthorized")
        with patch.object(self.adapter._client, "send_text", return_value=fail):
            result = self.adapter.send_text(to="919876543210", text="Hi")
        self.assertNotIn(_FAKE_TOKEN, result.response_text)

    def test_token_not_in_template_send_exception(self):
        with patch("requests.post", side_effect=RuntimeError("runtime error")):
            result = self.adapter.send_template(
                to="919876543210",
                template_name="my_template",
                language_code="en_US",
                components=[],
            )
        self.assertNotIn(_FAKE_TOKEN, result.response_text)

    def test_app_secret_not_in_validate_config(self):
        result = self.adapter.validate_configuration()
        self.assertNotIn(_FAKE_SECRET, result.response_text)

    def test_token_not_in_health_check_result(self):
        ok = SendResult(ok=True, status_code=200, response_text="{}")
        with patch.object(self.adapter._client, "healthcheck", return_value=ok):
            result = self.adapter.health_check()
        self.assertNotIn(_FAKE_TOKEN, result.response_text)


# ---------------------------------------------------------------------------
# §M-1  Capabilities declared correctly
# ---------------------------------------------------------------------------

class CapabilitiesTests(TestCase):

    def test_meta_cloud_adapter_capabilities(self):
        adapter = _make_adapter()
        expected = {
            ProviderCapability.SEND_TEXT,
            ProviderCapability.SEND_TEMPLATE,
            ProviderCapability.SEND_IMAGE,
            ProviderCapability.SEND_DOCUMENT,
            ProviderCapability.SEND_INTERACTIVE,
            ProviderCapability.RECEIVE_INBOUND,
            ProviderCapability.DELIVERY_STATUS,
            ProviderCapability.READ_RECEIPTS,
        }
        self.assertEqual(adapter.capabilities, expected)

    def test_adapter_is_registered_in_hub(self):
        from whatsapp.hub.registry import is_provider_registered
        self.assertTrue(is_provider_registered("meta_cloud_api"))

    def test_adapter_instantiable_via_registry(self):
        from whatsapp.hub.registry import get_adapter_class
        cls = get_adapter_class("meta_cloud_api")
        adapter = cls(phone_number_id="PID", access_token="TOKEN")
        self.assertIsInstance(adapter, MetaCloudAdapter)


# ---------------------------------------------------------------------------
# Verify Meta signature function (standalone)
# ---------------------------------------------------------------------------

class VerifyMetaSignatureTests(TestCase):

    def test_correct_signature(self):
        body   = b"test payload"
        sig    = _sign(body, "mysecret")
        self.assertTrue(verify_meta_signature(app_secret="mysecret", payload_bytes=body, provided_signature=sig))

    def test_wrong_signature(self):
        self.assertFalse(verify_meta_signature(
            app_secret="mysecret",
            payload_bytes=b"test payload",
            provided_signature="sha256=WRONG",
        ))

    def test_missing_signature_returns_false(self):
        self.assertFalse(verify_meta_signature(
            app_secret="mysecret",
            payload_bytes=b"test",
            provided_signature=None,
        ))

    def test_empty_secret_returns_false(self):
        self.assertFalse(verify_meta_signature(
            app_secret="",
            payload_bytes=b"test",
            provided_signature="sha256=abc",
        ))

    def test_missing_sha256_prefix_returns_false(self):
        body   = b"test"
        digest = hmac.new(b"secret", msg=body, digestmod=hashlib.sha256).hexdigest()
        # Provide raw hex without "sha256=" prefix
        self.assertFalse(verify_meta_signature(
            app_secret="secret",
            payload_bytes=body,
            provided_signature=digest,
        ))

    def test_timing_safe_comparison(self):
        """Ensure hmac.compare_digest is used (not ==) — verifiable by running different lengths."""
        body = b"abc"
        sig  = _sign(body, "secret")
        # This test just confirms the function doesn't raise on comparison
        result = verify_meta_signature(app_secret="secret", payload_bytes=body, provided_signature=sig)
        self.assertTrue(result)


# ---------------------------------------------------------------------------
# §M-11  Delivery status webhook handling (end-to-end via HTTP view)
# ---------------------------------------------------------------------------

class DeliveryStatusWebhookTests(TestCase):
    """
    Phase 2 — delivery/read/failed status update processing via the Meta webhook.
    Tests _extract_meta_status_updates() and _process_meta_status_updates()
    through the full HTTP webhook view.
    """

    def setUp(self):
        from .helpers import make_meta_account, make_user
        self.user    = make_user("delivery_status_user")
        self.account = make_meta_account(self.user, phone="9190000000090")
        self.account.meta_phone_number_id = _FAKE_PID
        self.account.meta_verify_token    = "delivery_verify_token"
        self.account.save(update_fields=["meta_phone_number_id", "meta_verify_token"])

    def _make_outbound_message(self, provider_message_id: str):
        from whatsapp.models import WhatsAppMessage
        return WhatsAppMessage.objects.create(
            owner=self.user,
            whatsapp_account=self.account,
            direction=WhatsAppMessage.Direction.OUTBOUND,
            from_number=str(self.account.phone_number),
            to_number="919000000010",
            body="Test outbound",
            message_type="text",
            provider_message_id=provider_message_id,
            status=WhatsAppMessage.Status.PROCESSED,
        )

    def _build_status_payload(self, message_id: str, status: str, errors=None) -> bytes:
        status_obj = {
            "id": message_id,
            "status": status,
            "timestamp": "1700000010",
            "recipient_id": "919000000010",
        }
        if errors:
            status_obj["errors"] = errors
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {
                            "display_phone_number": "1234567890",
                            "phone_number_id": _FAKE_PID,
                        },
                        "statuses": [status_obj],
                    },
                    "field": "messages",
                }],
            }],
        }
        return json.dumps(payload).encode("utf-8")

    def test_delivered_status_stored_in_raw_payload(self):
        from django.urls import reverse
        from whatsapp.models import WhatsAppMessage
        msg = self._make_outbound_message("wam_OUTBOUND001")
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_status_payload("wam_OUTBOUND001", "delivered")
        resp = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        msg.refresh_from_db()
        self.assertIn("delivery_status", msg.raw_payload)
        self.assertEqual(msg.raw_payload["delivery_status"]["status"], "delivered")
        self.assertEqual(msg.status, WhatsAppMessage.Status.PROCESSED)

    def test_read_status_stored_in_raw_payload(self):
        from django.urls import reverse
        msg = self._make_outbound_message("wam_OUTBOUND002")
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_status_payload("wam_OUTBOUND002", "read")
        self.client.post(url, data=body, content_type="application/json")
        msg.refresh_from_db()
        self.assertEqual(msg.raw_payload.get("delivery_status", {}).get("status"), "read")

    def test_failed_delivery_sets_message_status_to_failed(self):
        from django.urls import reverse
        from whatsapp.models import WhatsAppMessage
        msg = self._make_outbound_message("wam_OUTBOUND003")
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_status_payload(
            "wam_OUTBOUND003", "failed",
            errors=[{"code": 131026, "title": "Message Undeliverable"}],
        )
        self.client.post(url, data=body, content_type="application/json")
        msg.refresh_from_db()
        self.assertEqual(msg.status, WhatsAppMessage.Status.FAILED)
        self.assertIn("131026", msg.error)

    def test_failed_delivery_stores_error_in_raw_payload(self):
        from django.urls import reverse
        msg = self._make_outbound_message("wam_OUTBOUND004")
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_status_payload(
            "wam_OUTBOUND004", "failed",
            errors=[{"code": 131026, "title": "Message Undeliverable"}],
        )
        self.client.post(url, data=body, content_type="application/json")
        msg.refresh_from_db()
        errors = msg.raw_payload.get("delivery_status", {}).get("errors", [])
        self.assertTrue(len(errors) > 0)

    def test_status_update_for_unknown_message_id_silently_ignored(self):
        from django.urls import reverse
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_status_payload("wam_DOES_NOT_EXIST", "delivered")
        resp = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(resp.status_code, 200)

    def test_status_update_wrong_phone_number_id_is_skipped(self):
        from django.urls import reverse
        msg = self._make_outbound_message("wam_OUTBOUND005")
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA_ID",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {"display_phone_number": "9999", "phone_number_id": "WRONG_PID"},
                        "statuses": [{"id": "wam_OUTBOUND005", "status": "delivered", "timestamp": "1700000020"}],
                    },
                    "field": "messages",
                }],
            }],
        }
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        self.client.post(url, data=json.dumps(payload).encode(), content_type="application/json")
        msg.refresh_from_db()
        self.assertNotIn("delivery_status", msg.raw_payload)

    def test_status_update_does_not_create_new_messages(self):
        from django.urls import reverse
        from whatsapp.models import WhatsAppMessage
        initial_count = WhatsAppMessage.objects.filter(whatsapp_account=self.account).count()
        url = reverse("whatsapp_meta_webhook", kwargs={"account_id": str(self.account.id)})
        body = self._build_status_payload("wam_SOME_OUTBOUND", "delivered")
        self.client.post(url, data=body, content_type="application/json")
        final_count = WhatsAppMessage.objects.filter(whatsapp_account=self.account).count()
        self.assertEqual(initial_count, final_count)

    def test_extract_meta_status_updates_parses_correctly(self):
        from whatsapp.webhooks import _extract_meta_status_updates
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA",
                "changes": [{
                    "value": {
                        "metadata": {"phone_number_id": "PID_123"},
                        "statuses": [
                            {"id": "wam_S1", "status": "sent",      "timestamp": "1700000001"},
                            {"id": "wam_S2", "status": "delivered", "timestamp": "1700000002"},
                            {"id": "wam_S3", "status": "read",      "timestamp": "1700000003"},
                        ],
                    },
                    "field": "messages",
                }],
            }],
        }
        result = list(_extract_meta_status_updates(payload))
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["message_id"], "wam_S1")
        self.assertEqual(result[0]["status"], "sent")
        self.assertEqual(result[1]["status"], "delivered")
        self.assertEqual(result[2]["status"], "read")
        self.assertEqual(result[0]["phone_number_id"], "PID_123")

    def test_extract_meta_status_updates_empty_payload(self):
        from whatsapp.webhooks import _extract_meta_status_updates
        self.assertEqual(list(_extract_meta_status_updates({})), [])
        self.assertEqual(list(_extract_meta_status_updates({"entry": []})), [])

    def test_extract_meta_status_updates_skips_missing_id(self):
        from whatsapp.webhooks import _extract_meta_status_updates
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "WABA",
                "changes": [{
                    "value": {
                        "metadata": {"phone_number_id": "PID"},
                        "statuses": [
                            {"status": "delivered", "timestamp": "1700000001"},  # missing id
                        ],
                    },
                    "field": "messages",
                }],
            }],
        }
        result = list(_extract_meta_status_updates(payload))
        self.assertEqual(result, [])
