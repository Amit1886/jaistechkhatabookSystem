"""
whatsapp.hub.adapters.meta_cloud_adapter
=========================================
Hub adapter wrapping the existing MetaCloudWhatsAppClient.

Implements the full WhatsAppProviderAdapter ABC for the official
WhatsApp Business Platform (Meta Cloud API / Graph API).

Capabilities: send_text, send_template, send_image, send_document,
              send_interactive, receive_inbound, delivery_status, read_receipts.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import requests

from whatsapp.hub.base import (
    AdapterResult,
    ConnectionStatus,
    ProviderCapability,
    WhatsAppProviderAdapter,
)
from whatsapp.providers.meta_cloud import MetaCloudWhatsAppClient

logger = logging.getLogger(__name__)


class MetaCloudAdapter(WhatsAppProviderAdapter):
    """
    Official Meta Cloud API adapter.

    Wraps whatsapp.providers.meta_cloud.MetaCloudWhatsAppClient
    and exposes the full WhatsAppProviderAdapter interface.
    """

    provider_key  = "meta_cloud_api"
    display_name  = "WhatsApp Cloud API (Meta Official)"
    capabilities  = frozenset({
        ProviderCapability.SEND_TEXT,
        ProviderCapability.SEND_TEMPLATE,
        ProviderCapability.SEND_IMAGE,
        ProviderCapability.SEND_DOCUMENT,
        ProviderCapability.SEND_INTERACTIVE,
        ProviderCapability.RECEIVE_INBOUND,
        ProviderCapability.DELIVERY_STATUS,
        ProviderCapability.READ_RECEIPTS,
    })

    def __init__(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        graph_version: str = "v20.0",
        app_secret: str = "",
    ) -> None:
        self._phone_number_id = (phone_number_id or "").strip()
        self._access_token    = (access_token or "").strip()
        self._graph_version   = (graph_version or "v20.0").strip() or "v20.0"
        self._app_secret      = (app_secret or "").strip()
        # Reuse the existing low-level client (no duplication of HTTP logic)
        self._client = MetaCloudWhatsAppClient(
            phone_number_id=self._phone_number_id,
            access_token=self._access_token,
            graph_version=self._graph_version,
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def validate_configuration(self) -> AdapterResult:
        missing = []
        if not self._phone_number_id:
            missing.append("phone_number_id")
        if not self._access_token:
            missing.append("access_token")
        if missing:
            return AdapterResult(
                ok=False,
                status_code=400,
                response_text=f"Missing required configuration: {', '.join(missing)}",
                provider=self.provider_key,
            )
        return AdapterResult(
            ok=True,
            status_code=200,
            response_text="Configuration is valid.",
            provider=self.provider_key,
        )

    def health_check(self) -> AdapterResult:
        res = self._client.healthcheck()
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=res.response_text,
            provider=self.provider_key,
        )

    def connect(self) -> AdapterResult:
        """Meta Cloud API is stateless — 'connecting' means verifying credentials."""
        cfg = self.validate_configuration()
        if not cfg.ok:
            return cfg
        return self.health_check()

    def disconnect(self) -> AdapterResult:
        """Meta Cloud API has no persistent session to tear down."""
        return AdapterResult(
            ok=True,
            status_code=200,
            response_text="Meta Cloud API is stateless; no session to disconnect.",
            provider=self.provider_key,
        )

    def get_connection_status(self) -> ConnectionStatus:
        cfg = self.validate_configuration()
        if not cfg.ok:
            return ConnectionStatus(
                connected=False,
                status_label="not_configured",
                detail=cfg.response_text,
            )
        try:
            res = self._client.healthcheck()
            if res.ok:
                return ConnectionStatus(
                    connected=True,
                    status_label="connected",
                    detail="Meta Cloud API responding normally.",
                )
            return ConnectionStatus(
                connected=False,
                status_label="error",
                detail=f"HTTP {res.status_code}",
            )
        except Exception as exc:
            return ConnectionStatus(
                connected=False,
                status_label="error",
                detail=str(exc),
            )

    # ------------------------------------------------------------------
    # Outbound messaging
    # ------------------------------------------------------------------

    def send_text(self, *, to: str, text: str, **kwargs: Any) -> AdapterResult:
        res = self._client.send_text(to=to, text=text)
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=res.response_text,
            provider=self.provider_key,
            provider_message_id=res.message_id,
        )

    def send_template(
        self,
        *,
        to: str,
        template_name: str,
        language_code: str,
        components: list[dict],
        **kwargs: Any,
    ) -> AdapterResult:
        """Send a Meta-approved HSM template message."""
        to = (to or "").strip().lstrip("+")
        if not to or not template_name:
            return AdapterResult(
                ok=False, status_code=400,
                response_text="Missing to/template_name",
                provider=self.provider_key,
            )
        url = self._client._url(f"{self._phone_number_id}/messages")
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code or "en_US"},
                "components": components or [],
            },
        }
        try:
            resp = requests.post(url, json=payload, headers=self._client._headers(), timeout=20)
            msg_id = self._extract_message_id(resp)
            return AdapterResult(
                ok=resp.ok,
                status_code=resp.status_code,
                response_text=resp.text,
                provider=self.provider_key,
                provider_message_id=msg_id,
            )
        except Exception as exc:
            logger.exception("MetaCloudAdapter.send_template failed")
            return AdapterResult(
                ok=False, status_code=0,
                response_text=f"{type(exc).__name__}: {exc}",
                provider=self.provider_key,
            )

    def send_media(
        self,
        *,
        to: str,
        media_type: str,
        link: str,
        caption: str = "",
        filename: str = "",
        **kwargs: Any,
    ) -> AdapterResult:
        """Send image or document via link. Audio/video stubs return 501."""
        if media_type == "image":
            res = self._client.send_image_link(to=to, link=link, caption=caption)
        elif media_type == "document":
            res = self._client.send_document_link(
                to=to, link=link,
                filename=filename or "document.pdf",
                caption=caption,
            )
        else:
            return AdapterResult(
                ok=False, status_code=501,
                response_text=f"Media type '{media_type}' not yet implemented for Meta Cloud.",
                provider=self.provider_key,
            )
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=res.response_text,
            provider=self.provider_key,
            provider_message_id=getattr(res, "message_id", ""),
        )

    def send_interactive_message(
        self,
        *,
        to: str,
        interactive: dict,
        **kwargs: Any,
    ) -> AdapterResult:
        """Send a Meta interactive message (buttons / list picker)."""
        to = (to or "").strip().lstrip("+")
        if not to or not interactive:
            return AdapterResult(
                ok=False, status_code=400,
                response_text="Missing to/interactive payload",
                provider=self.provider_key,
            )
        url = self._client._url(f"{self._phone_number_id}/messages")
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        try:
            resp = requests.post(url, json=payload, headers=self._client._headers(), timeout=20)
            msg_id = self._extract_message_id(resp)
            return AdapterResult(
                ok=resp.ok,
                status_code=resp.status_code,
                response_text=resp.text,
                provider=self.provider_key,
                provider_message_id=msg_id,
            )
        except Exception as exc:
            logger.exception("MetaCloudAdapter.send_interactive_message failed")
            return AdapterResult(
                ok=False, status_code=0,
                response_text=f"{type(exc).__name__}: {exc}",
                provider=self.provider_key,
            )

    # ------------------------------------------------------------------
    # Inbound
    # ------------------------------------------------------------------

    def process_incoming_webhook(
        self,
        *,
        raw_body: bytes,
        headers: dict,
    ) -> list[dict]:
        """
        Parse and authenticate a Meta Cloud API inbound webhook.
        Validates X-Hub-Signature-256 when app_secret is configured.
        Returns [] on failure (do not raise).
        """
        from whatsapp.providers.meta_cloud import verify_meta_signature
        from whatsapp.webhooks import _extract_meta_messages

        # Signature validation
        if self._app_secret:
            sig = (headers.get("X-Hub-Signature-256") or "").strip()
            if not verify_meta_signature(
                app_secret=self._app_secret,
                payload_bytes=raw_body,
                provided_signature=sig,
            ):
                logger.warning("MetaCloudAdapter: webhook signature validation failed")
                return []

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception:
            return []

        return list(_extract_meta_messages(payload))

    def normalize_delivery_status(self, *, raw_status: dict) -> str:
        """Map Meta delivery status strings to canonical values."""
        status = str(raw_status.get("status") or "").lower()
        return {
            "sent":      "sent",
            "delivered": "delivered",
            "read":      "read",
            "failed":    "failed",
            "deleted":   "deleted",
        }.get(status, "unknown")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_message_id(resp) -> str:
        try:
            data = resp.json() if resp.text else {}
            msgs = data.get("messages") if isinstance(data, dict) else None
            if isinstance(msgs, list) and msgs:
                return str(msgs[0].get("id") or "")
        except Exception:
            pass
        return ""
