"""
whatsapp.hub.adapters.web_gateway_adapter
==========================================
Hub adapter wrapping the existing WebGatewayWhatsAppClient.

Implements WhatsAppProviderAdapter for the optional QR-based Node.js gateway.

IMPORTANT DISCLAIMER:
  Automating WhatsApp Web / the WhatsApp Business App via non-official clients
  may violate WhatsApp Terms of Service.
  Use the official Meta Cloud API (MetaCloudAdapter) whenever possible.
  This adapter is provided for development and testing environments ONLY.

Capabilities: send_text, send_image (fallback), send_document (fallback),
              receive_inbound, qr_auth.
Does NOT support: send_template, send_interactive, delivery_status, read_receipts.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from whatsapp.hub.base import (
    AdapterResult,
    ConnectionStatus,
    ProviderCapability,
    WhatsAppProviderAdapter,
)
from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

logger = logging.getLogger(__name__)

_CONNECTED_STATES = frozenset({"connected", "authenticated", "ready", "open"})


class WebGatewayAdapter(WhatsAppProviderAdapter):
    """
    QR / Web-Gateway adapter.

    Wraps whatsapp.providers.web_gateway.WebGatewayWhatsAppClient
    and exposes the WhatsAppProviderAdapter interface.

    ToS Warning is intentionally part of this class docstring and the
    display_name label shown in the UI.
    """

    provider_key  = "web_gateway"
    display_name  = "WhatsApp Web / QR Gateway (Dev Only ⚠️)"
    capabilities  = frozenset({
        ProviderCapability.SEND_TEXT,
        ProviderCapability.SEND_IMAGE,      # Text-link fallback
        ProviderCapability.SEND_DOCUMENT,   # Text-link fallback
        ProviderCapability.RECEIVE_INBOUND,
        ProviderCapability.QR_AUTH,
    })

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str = "",
        session_id: str = "",
        webhook_url: str = "",
        webhook_secret: str = "",
    ) -> None:
        self._base_url = (base_url or "").rstrip("/")
        # Reuse existing low-level client
        self._client = WebGatewayWhatsAppClient(
            base_url=base_url,
            api_key=api_key,
            session_id=session_id,
            webhook_url=webhook_url,
            webhook_secret=webhook_secret,
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def validate_configuration(self) -> AdapterResult:
        if not self._base_url:
            return AdapterResult(
                ok=False,
                status_code=400,
                response_text="Missing required configuration: base_url (Node.js gateway URL)",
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
        """Request a QR code from the gateway to initiate session auth."""
        cfg = self.validate_configuration()
        if not cfg.ok:
            return cfg
        res = self._client.request_qr()
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=res.response_text,
            provider=self.provider_key,
        )

    def disconnect(self) -> AdapterResult:
        """
        Disconnect active session from gateway.
        Safe to call even when already disconnected or offline.
        """
        try:
            res = self._client.disconnect()
            return AdapterResult(
                ok=True,
                status_code=res.status_code if res.ok else 200,
                response_text="Disconnected successfully.",
                provider=self.provider_key,
            )
        except Exception as e:
            return AdapterResult(
                ok=True,
                status_code=200,
                response_text=f"Disconnect processed locally: {e}",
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
        res = self._client.get_status()
        if res.status_code == 503 or "gateway_unreachable" in (res.response_text or ""):
            return ConnectionStatus(
                connected=False,
                status_label="disconnected",
                detail="Gateway process is not running or unreachable.",
            )
        if not res.ok:
            return ConnectionStatus(
                connected=False,
                status_label="error",
                detail=f"HTTP {res.status_code}: {(res.response_text or '')[:200]}",
            )
        try:
            data = json.loads(res.response_text) if res.response_text else {}
            raw_status = str(data.get("status") or data.get("state") or "").lower()
            connected = raw_status in _CONNECTED_STATES
            label = "connected" if connected else ("connecting" if raw_status else "disconnected")
            return ConnectionStatus(
                connected=connected,
                status_label=label,
                detail=raw_status or "unknown",
                raw=data,
            )
        except Exception:
            return ConnectionStatus(
                connected=False,
                status_label="error",
                detail=f"Failed to parse status response: {(res.response_text or '')[:200]}",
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
        """
        Fallback: gateway does not support native media upload yet.
        Sends the link as a text message with an optional caption prefix.
        This behaviour is intentional and documented so callers can display a warning.
        """
        label = caption.strip() if caption else (media_type.capitalize() or "File")
        fallback_text = f"{label}: {link}".strip()
        res = self._client.send_text(to=to, text=fallback_text)
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=f"[media_fallback_as_text] {res.response_text}",
            provider=self.provider_key,
        )

    # send_template and send_interactive_message are intentionally NOT overridden
    # — the base class returns 501, which is correct for this provider.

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
        Parse a generic inbound webhook payload from the Node.js gateway.
        Secret validation is done upstream in the Django webhook view.
        This method only normalises the payload shape.
        """
        try:
            payload = json.loads((raw_body or b"{}").decode("utf-8"))
        except Exception:
            return []
        if not isinstance(payload, dict):
            return []

        from_number = str(
            payload.get("from") or payload.get("mobile") or payload.get("sender") or ""
        ).strip()
        if not from_number:
            return []

        msg_type   = str(payload.get("type") or payload.get("message_type") or "text").strip().lower()
        body       = str(payload.get("body") or payload.get("message") or payload.get("text") or "").strip()
        caption    = str(payload.get("caption") or "").strip()
        message_id = str(
            payload.get("message_id") or payload.get("id") or payload.get("external_id") or ""
        ).strip()[:120]

        # Normalise edge cases
        if msg_type == "location" and not body:
            body = "location"
        if not body and caption and msg_type in {"image", "document", "video"}:
            body = caption

        return [{
            "from_number":  from_number,
            "message_id":   message_id,
            "message_type": msg_type,
            "text":         body,
            "contact_name": str(payload.get("name") or "").strip(),
            "raw":          payload,
        }]

    def normalize_delivery_status(self, *, raw_status: dict) -> str:
        """Map gateway-specific delivery status strings to canonical values."""
        status = str(
            raw_status.get("status") or raw_status.get("delivery_status") or ""
        ).lower()
        if status in {"sent", "sending", "queued"}:
            return "sent"
        if status in {"delivered", "delivery_ack", "ack"}:
            return "delivered"
        if status in {"read", "seen", "viewed"}:
            return "read"
        if status in {"failed", "error", "undelivered", "rejected"}:
            return "failed"
        return "unknown"
