"""
whatsapp.providers.openwa
=========================
Low-level HTTP client for an OpenWA / WPPConnect-compatible REST gateway.

IMPORTANT — COMPLIANCE & SAFETY NOTICE
=======================================
OpenWA / WPPConnect automates WhatsApp Web using an unofficial browser
session.  Use of this library may violate WhatsApp Terms of Service and
can result in account suspension or permanent ban.

This client is provided STRICTLY for:
  - Development and integration testing
  - Authorized test accounts only
  - With the explicit consent of the WhatsApp account owner

DO NOT use this client for:
  - Unsolicited or bulk messaging
  - Scraping contacts or harvesting data
  - Anti-ban or rate-limit evasion techniques
  - Automated circumvention of WhatsApp restrictions
  - Any production messaging without platform-administrator approval

OPENWA_ENABLED must be False by default.  A platform administrator must
explicitly enable it and accept the compliance warning before use.

Never log access tokens, QR codes, session keys, or message content.
Never expose the management API key to the browser or in API responses.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

import requests
from requests import exceptions as req_exc

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Guard: check whether OpenWA integration is allowed in this environment.
# ---------------------------------------------------------------------------

def is_openwa_enabled() -> bool:
    """
    Return True only when OPENWA_ENABLED=true in the environment AND the
    platform administrator has explicitly enabled it.

    Default is False to prevent accidental activation in production.
    """
    import os
    val = str(os.environ.get("OPENWA_ENABLED", "false")).strip().lower()
    return val in {"1", "true", "yes", "on"}


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class OpenWAResult:
    ok: bool
    status_code: int
    response_text: str
    raw: dict = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        object.__setattr__(self, "raw", self.raw if self.raw is not None else {})


# ---------------------------------------------------------------------------
# Low-level client
# ---------------------------------------------------------------------------

class OpenWAClient:
    """
    Low-level HTTP client that talks to a WPPConnect / OpenWA-compatible
    Node.js gateway.

    The gateway is the same ``whatsapp_gateway`` Node.js service already
    present in this repo (using @wppconnect-team/wppconnect).  OpenWA is
    registered as a *separate provider key* (``openwa``) so it can coexist
    with ``web_gateway`` without sharing sessions or conflicting.

    All credential material (api_key, session_id) is kept server-side.
    QR image data is returned directly to the Django view and MUST NOT be
    logged or cached permanently.

    Security rules enforced here:
      - No credential is ever included in log statements.
      - QR payloads are never cached or stored beyond a single request.
      - session_id is validated to be non-empty before any call.
      - All network errors are caught and returned as error results.
    """

    COMPLIANCE_WARNING = (
        "⚠️  OpenWA uses unofficial WhatsApp Web automation. "
        "This may violate WhatsApp Terms of Service and can result in "
        "account restrictions or permanent bans. Use only for development "
        "and testing with explicitly authorized accounts."
    )

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str = "",
        session_id: str = "",
        webhook_url: str = "",
        webhook_secret: str = "",
    ) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self._api_key = (api_key or "").strip()          # NEVER log this
        self.session_id = (session_id or "").strip()
        self.webhook_url = (webhook_url or "").strip()
        self.webhook_secret = (webhook_secret or "").strip()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key:
            h["Authorization"] = f"Bearer {self._api_key}"
        return h

    def _guard_enabled(self) -> Optional[OpenWAResult]:
        """Return an error result if OpenWA is not enabled, else None."""
        if not is_openwa_enabled():
            return OpenWAResult(
                ok=False,
                status_code=403,
                response_text=(
                    "OpenWA is disabled. Set OPENWA_ENABLED=true and obtain "
                    "platform-administrator approval before use."
                ),
            )
        return None

    def _guard_session(self) -> Optional[OpenWAResult]:
        """Return an error result if session_id is missing."""
        if not self.session_id:
            return OpenWAResult(
                ok=False,
                status_code=400,
                response_text="Missing session_id — cannot make OpenWA API call.",
            )
        return None

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    def healthcheck(self) -> OpenWAResult:
        """Lightweight connectivity probe. Does NOT require OPENWA_ENABLED."""
        if not self.base_url:
            return OpenWAResult(ok=False, status_code=400, response_text="OpenWA base_url not configured.")
        url = f"{self.base_url}/health"
        try:
            resp = requests.get(url, headers=self._headers(), timeout=10)
            return OpenWAResult(ok=resp.ok, status_code=resp.status_code, response_text=resp.text)
        except req_exc.ConnectionError as exc:
            logger.warning("OpenWA healthcheck: gateway unreachable at %s", url)
            return OpenWAResult(ok=False, status_code=503, response_text="openwa_gateway_unreachable")
        except Exception as exc:
            logger.exception("OpenWA healthcheck: unexpected error")
            return OpenWAResult(ok=False, status_code=0, response_text=f"{type(exc).__name__}")

    def request_qr(self, *, timeout_ms: int = 25000) -> OpenWAResult:
        """
        Request (or re-request) a QR code for the session.

        Returns the QR as a data-URL in response_text when ok=True.
        Returns ok=False with a descriptive error on failure.

        SECURITY: Do NOT log or cache the returned QR payload.
        """
        guard = self._guard_enabled()
        if guard:
            return guard
        err = self._guard_session()
        if err:
            return err

        url = f"{self.base_url}/sessions/qr"
        payload: dict[str, Any] = {
            "session_id": self.session_id,
            "wait_for_qr": True,
            "timeout_ms": int(timeout_ms or 25000),
        }
        if self.webhook_url:
            payload["webhook_url"] = self.webhook_url
        if self.webhook_secret:
            payload["webhook_secret"] = self.webhook_secret

        http_timeout = max(12.0, float(timeout_ms or 25000) / 1000.0 + 10.0)
        try:
            resp = requests.post(url, json=payload, headers=self._headers(), timeout=http_timeout)
            return OpenWAResult(ok=resp.ok, status_code=resp.status_code, response_text=resp.text)
        except req_exc.ConnectionError:
            logger.warning("OpenWA request_qr: gateway unreachable at %s", url)
            return OpenWAResult(ok=False, status_code=503, response_text="openwa_gateway_unreachable")
        except Exception as exc:
            logger.exception("OpenWA request_qr: unexpected error")
            return OpenWAResult(ok=False, status_code=0, response_text=f"{type(exc).__name__}")

    def get_status(self) -> OpenWAResult:
        """Poll the gateway for this session's current status."""
        guard = self._guard_enabled()
        if guard:
            return guard
        err = self._guard_session()
        if err:
            return err

        url = f"{self.base_url}/sessions/status"
        params: dict[str, Any] = {"session_id": self.session_id}
        if self.webhook_url:
            params["webhook_url"] = self.webhook_url
        if self.webhook_secret:
            params["webhook_secret"] = self.webhook_secret

        try:
            resp = requests.get(url, params=params, headers=self._headers(), timeout=15)
            return OpenWAResult(ok=resp.ok, status_code=resp.status_code, response_text=resp.text)
        except req_exc.ConnectionError:
            logger.warning("OpenWA get_status: gateway unreachable at %s", url)
            return OpenWAResult(ok=False, status_code=503, response_text="openwa_gateway_unreachable")
        except Exception as exc:
            logger.exception("OpenWA get_status: unexpected error")
            return OpenWAResult(ok=False, status_code=0, response_text=f"{type(exc).__name__}")

    def disconnect(self, *, destroy_auth: bool = False) -> OpenWAResult:
        """
        Logout / destroy the active session.

        When destroy_auth=True the session auth files are also removed,
        forcing a new QR scan on next connect.
        """
        guard = self._guard_enabled()
        if guard:
            return guard
        err = self._guard_session()
        if err:
            return err

        url = f"{self.base_url}/session/logout"
        payload = {"session_id": self.session_id, "destroy_auth": bool(destroy_auth)}
        try:
            resp = requests.post(url, json=payload, headers=self._headers(), timeout=20)
            return OpenWAResult(ok=resp.ok, status_code=resp.status_code, response_text=resp.text)
        except req_exc.ConnectionError:
            logger.warning("OpenWA disconnect: gateway unreachable at %s", url)
            return OpenWAResult(ok=False, status_code=503, response_text="openwa_gateway_unreachable")
        except Exception as exc:
            logger.exception("OpenWA disconnect: unexpected error")
            return OpenWAResult(ok=False, status_code=0, response_text=f"{type(exc).__name__}")

    def reconnect(self, *, wait_for_qr: bool = False, timeout_ms: int = 15000) -> OpenWAResult:
        """Force a session restart, optionally waiting for a new QR."""
        guard = self._guard_enabled()
        if guard:
            return guard
        err = self._guard_session()
        if err:
            return err

        url = f"{self.base_url}/sessions/reconnect"
        payload: dict[str, Any] = {
            "session_id": self.session_id,
            "wait_for_qr": bool(wait_for_qr),
            "timeout_ms": int(timeout_ms or 15000),
        }
        if self.webhook_url:
            payload["webhook_url"] = self.webhook_url
        if self.webhook_secret:
            payload["webhook_secret"] = self.webhook_secret

        try:
            resp = requests.post(url, json=payload, headers=self._headers(), timeout=40)
            return OpenWAResult(ok=resp.ok, status_code=resp.status_code, response_text=resp.text)
        except req_exc.ConnectionError:
            logger.warning("OpenWA reconnect: gateway unreachable at %s", url)
            return OpenWAResult(ok=False, status_code=503, response_text="openwa_gateway_unreachable")
        except Exception as exc:
            logger.exception("OpenWA reconnect: unexpected error")
            return OpenWAResult(ok=False, status_code=0, response_text=f"{type(exc).__name__}")

    # ------------------------------------------------------------------
    # Outbound messaging
    # ------------------------------------------------------------------

    def send_text(self, *, to: str, text: str) -> OpenWAResult:
        """
        Send a plain-text message to an explicitly authorized test recipient.

        SAFETY GUARDS enforced:
          - OPENWA_ENABLED must be True.
          - session_id must be set.
          - 'to' and 'text' must both be non-empty.

        Never send to unvetted numbers.  Caller MUST verify recipient
        authorization and consent before calling this method.
        """
        guard = self._guard_enabled()
        if guard:
            return guard
        err = self._guard_session()
        if err:
            return err

        to = (to or "").strip()
        text = (text or "").strip()
        if not to or not text:
            return OpenWAResult(ok=False, status_code=400, response_text="Missing 'to' or 'text'.")

        url = f"{self.base_url}/messages/text"
        payload = {"session_id": self.session_id, "to": to, "text": text}
        try:
            resp = requests.post(url, json=payload, headers=self._headers(), timeout=20)
            return OpenWAResult(ok=resp.ok, status_code=resp.status_code, response_text=resp.text)
        except req_exc.ConnectionError:
            logger.warning("OpenWA send_text: gateway unreachable at %s", url)
            return OpenWAResult(ok=False, status_code=503, response_text="openwa_gateway_unreachable")
        except Exception as exc:
            logger.exception("OpenWA send_text: unexpected error")
            return OpenWAResult(ok=False, status_code=0, response_text=f"{type(exc).__name__}")

    def send_media(
        self,
        *,
        to: str,
        media_type: str,
        link: str,
        caption: str = "",
    ) -> OpenWAResult:
        """
        Send media as a text-link fallback (gateway does not support native
        binary upload through this REST endpoint).
        """
        guard = self._guard_enabled()
        if guard:
            return guard
        label = (caption.strip() or media_type.capitalize() or "File")
        fallback = f"{label}: {link}".strip()
        return self.send_text(to=to, text=fallback)
