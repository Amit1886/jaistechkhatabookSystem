"""
whatsapp.hub.adapters.openwa_adapter
======================================
Hub adapter for the OpenWA / WPPConnect-compatible development gateway.

COMPLIANCE NOTICE
-----------------
OpenWA uses unofficial WhatsApp Web browser automation.
This is NOT a Meta-approved Business Platform API.

  ⚠️  Using this adapter may violate WhatsApp Terms of Service.
  ⚠️  Accounts may be restricted or permanently banned.
  ⚠️  Use ONLY for development, with authorized test accounts.
  ⚠️  Never use for unsolicited bulk messaging or contact scraping.

Environment guard
-----------------
  OPENWA_ENABLED=false   (default — inactive)
  OPENWA_ENABLED=true    (development activation — must be set intentionally)
  OPENWA_BASE_URL        (URL of the Node.js gateway process)
  OPENWA_API_KEY         (Bearer token for gateway auth — NEVER exposed to browser)
  OPENWA_SESSION_STORAGE_PATH  (optional: override .sessions path inside gateway)

The adapter refuses all operations when OPENWA_ENABLED is false or absent.

Capabilities
------------
  send_text, send_image (text-link fallback), send_document (text-link fallback),
  receive_inbound, qr_auth.

NOT supported: send_template, send_interactive, delivery_status, read_receipts.

Tenant isolation
-----------------
Every session_id is scoped to a single WhatsAppAccount (and therefore a single
owner/tenant).  The Django layer (switch_service, views) is responsible for
ensuring ownership before calling any adapter method.  This adapter does NOT
trust session IDs from the browser — session IDs are always derived
server-side from account.gateway_session_id (scoped to the account row
owned by the requesting user).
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
from whatsapp.providers.openwa import OpenWAClient, is_openwa_enabled

logger = logging.getLogger(__name__)

_CONNECTED_STATES = frozenset({"connected", "authenticated", "ready", "open"})

COMPLIANCE_BANNER = (
    "⚠️  OpenWA Development Adapter — UNOFFICIAL WhatsApp Web automation. "
    "May violate WhatsApp ToS. Account suspension risk. "
    "For development & authorized testing ONLY. "
    "Not for production bulk messaging."
)


class OpenWAAdapter(WhatsAppProviderAdapter):
    """
    Development-only QR / OpenWA adapter.

    Wraps whatsapp.providers.openwa.OpenWAClient and exposes the full
    WhatsAppProviderAdapter interface.

    All messaging operations short-circuit with a clear error when
    OPENWA_ENABLED is false (the default).

    PROVIDER KEY: ``openwa``  — distinct from ``web_gateway`` so both
    can coexist in the registry without conflicting session namespaces.
    """

    provider_key  = "openwa"
    display_name  = "OpenWA / WPPConnect Dev Gateway (⚠️ Unofficial — Dev Only)"
    capabilities  = frozenset({
        ProviderCapability.SEND_TEXT,
        ProviderCapability.SEND_IMAGE,      # text-link fallback
        ProviderCapability.SEND_DOCUMENT,   # text-link fallback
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
        self._client = OpenWAClient(
            base_url=base_url,
            api_key=api_key,
            session_id=session_id,
            webhook_url=webhook_url,
            webhook_secret=webhook_secret,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _disabled_result(method: str) -> AdapterResult:
        """Return a consistent 403 result when OpenWA is not enabled."""
        return AdapterResult(
            ok=False,
            status_code=403,
            response_text=(
                f"OpenWA is disabled (OPENWA_ENABLED=false). "
                f"Cannot call {method}. "
                "Set OPENWA_ENABLED=true with platform-administrator approval."
            ),
            provider="openwa",
        )

    # ------------------------------------------------------------------
    # Configuration & lifecycle
    # ------------------------------------------------------------------

    def validate_configuration(self) -> AdapterResult:
        """
        Validate that base_url is present and OPENWA_ENABLED is true.
        Does NOT make network calls.
        """
        if not is_openwa_enabled():
            return AdapterResult(
                ok=False,
                status_code=403,
                response_text="OPENWA_ENABLED is false. Configuration cannot be activated.",
                provider=self.provider_key,
            )
        if not self._client.base_url:
            return AdapterResult(
                ok=False,
                status_code=400,
                response_text=(
                    "Missing OPENWA_BASE_URL. Set the URL of the Node.js gateway "
                    "(e.g. http://localhost:3100) before activating OpenWA."
                ),
                provider=self.provider_key,
            )
        if not self._client.session_id:
            return AdapterResult(
                ok=False,
                status_code=400,
                response_text=(
                    "Missing session_id. Each tenant account requires a unique "
                    "session_id (gateway_session_id field on WhatsAppAccount)."
                ),
                provider=self.provider_key,
            )
        return AdapterResult(
            ok=True,
            status_code=200,
            response_text=(
                f"OpenWA configuration is valid. {COMPLIANCE_BANNER}"
            ),
            provider=self.provider_key,
        )

    def health_check(self) -> AdapterResult:
        """
        Lightweight gateway connectivity probe.
        Works even when OPENWA_ENABLED is false (to detect gateway up/down).
        """
        res = self._client.healthcheck()
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=res.response_text,
            provider=self.provider_key,
        )

    def connect(self) -> AdapterResult:
        """
        Initiate a QR session.

        Returns the QR image data-URL in response_text when ok=True.
        The caller (view layer) MUST display the QR only to the account
        owner and MUST NOT cache or log the returned QR payload.

        Returns ok=False with status 403 when OPENWA_ENABLED is false.
        """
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
        Logout the active session and optionally destroy auth files.

        Safe to call even when already disconnected.
        """
        if not is_openwa_enabled():
            # Disconnecting while disabled is a no-op success (safe).
            return AdapterResult(
                ok=True,
                status_code=200,
                response_text="OpenWA is disabled — session is already inactive.",
                provider=self.provider_key,
            )
        res = self._client.disconnect(destroy_auth=False)
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=res.response_text,
            provider=self.provider_key,
        )

    def get_connection_status(self) -> ConnectionStatus:
        """Return current connection state. Fast / no side-effects."""
        if not is_openwa_enabled():
            return ConnectionStatus(
                connected=False,
                status_label="disabled_by_admin",
                detail="OpenWA is disabled (OPENWA_ENABLED=false).",
            )
        cfg = self.validate_configuration()
        if not cfg.ok:
            return ConnectionStatus(
                connected=False,
                status_label="not_configured",
                detail=cfg.response_text,
            )
        res = self._client.get_status()
        if res.status_code == 503 or "openwa_gateway_unreachable" in (res.response_text or ""):
            return ConnectionStatus(
                connected=False,
                status_label="disconnected",
                detail="OpenWA gateway process is not running or unreachable.",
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
                detail=f"Failed to parse status: {(res.response_text or '')[:200]}",
            )

    # ------------------------------------------------------------------
    # Outbound messaging
    # ------------------------------------------------------------------

    def send_text(self, *, to: str, text: str, **kwargs: Any) -> AdapterResult:
        """
        Send a plain-text message to an explicitly authorized test recipient.

        SAFETY: OPENWA_ENABLED must be True, session must be active, and
        the recipient must be pre-authorized. Never call this for unsolicited
        or bulk messaging.
        """
        if not is_openwa_enabled():
            return self._disabled_result("send_text")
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
        Send media as a text-link fallback.

        The gateway does not yet support native binary media upload through
        this REST endpoint.  The link is sent as a plain-text message with
        an optional caption — this is intentional and documented.
        """
        if not is_openwa_enabled():
            return self._disabled_result("send_media")
        res = self._client.send_media(to=to, media_type=media_type, link=link, caption=caption)
        return AdapterResult(
            ok=res.ok,
            status_code=res.status_code,
            response_text=f"[media_fallback_as_text] {res.response_text}",
            provider=self.provider_key,
        )

    # send_template and send_interactive_message are intentionally NOT
    # overridden — the base class returns 501, which is correct for OpenWA.
    # OpenWA does NOT support Meta-approved HSM templates or interactive messages.

    # ------------------------------------------------------------------
    # Inbound webhook processing
    # ------------------------------------------------------------------

    def process_incoming_webhook(
        self,
        *,
        raw_body: bytes,
        headers: dict,
    ) -> list[dict]:
        """
        Parse a WPPConnect-style inbound webhook payload.

        Secret validation is done upstream in the Django webhook view.
        This method only normalises the payload shape.

        Returns [] (not raises) on invalid or unauthenticated payloads.
        NEVER logs message content, sender numbers, or personal data.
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

        msg_type = str(
            payload.get("type") or payload.get("message_type") or "text"
        ).strip().lower()
        body = str(
            payload.get("body") or payload.get("message") or payload.get("text") or ""
        ).strip()
        caption = str(payload.get("caption") or "").strip()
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
        """Map WPPConnect delivery status strings to canonical values."""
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
