"""
whatsapp.hub.base
=================
Stable abstract adapter interface for all WhatsApp providers.

Every provider adapter MUST:
  - Subclass WhatsAppProviderAdapter
  - Declare provider_key, display_name, and capabilities
  - Be registered in the ProviderRegistry (whatsapp.hub.registry)
  - Implement all @abstractmethod methods
  - Never raise uncaught exceptions from methods that call external services
  - Never log/print access tokens, session keys, or message body content
  - Never execute arbitrary code from user/admin-supplied data

Optional methods (send_template, send_media, send_interactive_message) return a
501 Not Implemented AdapterResult by default. Providers should override only what
they genuinely support and declare it in their capabilities frozenset.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ---------------------------------------------------------------------------
# Capability declarations
# ---------------------------------------------------------------------------

class ProviderCapability(str, Enum):
    """
    Capabilities a provider adapter may declare.
    Only declared capabilities should be exposed as working controls in the UI.
    """
    SEND_TEXT            = "send_text"
    SEND_TEMPLATE        = "send_template"        # Meta-approved template messages
    SEND_IMAGE           = "send_image"
    SEND_DOCUMENT        = "send_document"
    SEND_AUDIO           = "send_audio"
    SEND_VIDEO           = "send_video"
    SEND_INTERACTIVE     = "send_interactive"      # Buttons / list messages
    SEND_LOCATION        = "send_location"
    RECEIVE_INBOUND      = "receive_inbound"       # Supports inbound webhooks
    QR_AUTH              = "qr_auth"               # QR code session authentication
    DELIVERY_STATUS      = "delivery_status"       # Delivery / read receipts
    READ_RECEIPTS        = "read_receipts"
    MEDIA_UPLOAD         = "media_upload"          # Native media upload to provider


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AdapterResult:
    """
    Unified result object returned by all adapter operations.
    Replaces the per-provider SendResult / GatewayResult types.
    """
    ok: bool
    status_code: int
    response_text: str
    provider: str
    provider_message_id: str = ""
    raw: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ConnectionStatus:
    """
    Snapshot of a provider's current connection state.
    status_label maps to WhatsAppAccount.Status choice values.
    """
    connected: bool
    status_label: str   # "not_configured" | "disconnected" | "connecting" | "connected" | "active" | "paused" | "error" | "disabled_by_admin"
    detail: str = ""
    raw: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Abstract adapter interface
# ---------------------------------------------------------------------------

class WhatsAppProviderAdapter(abc.ABC):
    """
    Stable adapter contract for all WhatsApp providers.

    Subclasses MUST declare:
        provider_key  : str           — matches WhatsAppAccount.Provider TextChoices value
        display_name  : str           — human-readable name for UI display
        capabilities  : frozenset     — subset of ProviderCapability values
    """

    # Subclasses MUST set these at class level
    provider_key: str = ""
    display_name: str = ""
    capabilities: frozenset[ProviderCapability] = frozenset()

    # ------------------------------------------------------------------
    # Configuration & connection lifecycle
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def validate_configuration(self) -> AdapterResult:
        """
        Validate that all required credentials/settings are present and well-formed.
        MUST NOT make any network calls.
        Returns ok=True if configuration is sufficient to attempt connection.
        """

    @abc.abstractmethod
    def connect(self) -> AdapterResult:
        """
        Initiate connection to the provider.
        For Meta Cloud API: verify token / healthcheck.
        For QR gateway: request QR code.
        """

    @abc.abstractmethod
    def disconnect(self) -> AdapterResult:
        """
        Gracefully close/pause the provider session.
        Must be safe to call even when already disconnected.
        """

    @abc.abstractmethod
    def get_connection_status(self) -> ConnectionStatus:
        """
        Return current connection state without side effects.
        Called frequently (dashboard polling); must be fast.
        """

    @abc.abstractmethod
    def health_check(self) -> AdapterResult:
        """
        Lightweight connectivity probe. Makes a minimal real network call.
        Must complete within ~15 seconds.
        """

    # ------------------------------------------------------------------
    # Outbound messaging
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def send_text(self, *, to: str, text: str, **kwargs: Any) -> AdapterResult:
        """Send a plain text WhatsApp message."""

    def send_template(
        self,
        *,
        to: str,
        template_name: str,
        language_code: str,
        components: list[dict],
        **kwargs: Any,
    ) -> AdapterResult:
        """
        Send a Meta-approved HSM template message.
        Only available when ProviderCapability.SEND_TEMPLATE is declared.
        """
        return AdapterResult(
            ok=False,
            status_code=501,
            response_text="send_template is not supported by this provider.",
            provider=self.provider_key,
        )

    def send_media(
        self,
        *,
        to: str,
        media_type: str,    # "image" | "document" | "audio" | "video"
        link: str,
        caption: str = "",
        filename: str = "",
        **kwargs: Any,
    ) -> AdapterResult:
        """
        Send a media message (image, document, audio, video).
        Only available when the corresponding ProviderCapability is declared.
        """
        return AdapterResult(
            ok=False,
            status_code=501,
            response_text=f"send_media(type={media_type}) is not supported by this provider.",
            provider=self.provider_key,
        )

    def send_interactive_message(
        self,
        *,
        to: str,
        interactive: dict,    # Meta interactive object (buttons/list)
        **kwargs: Any,
    ) -> AdapterResult:
        """
        Send an interactive message (quick-reply buttons, list picker).
        Only available when ProviderCapability.SEND_INTERACTIVE is declared.
        """
        return AdapterResult(
            ok=False,
            status_code=501,
            response_text="send_interactive_message is not supported by this provider.",
            provider=self.provider_key,
        )

    # ------------------------------------------------------------------
    # Inbound processing
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def process_incoming_webhook(
        self,
        *,
        raw_body: bytes,
        headers: dict,
    ) -> list[dict]:
        """
        Parse, authenticate, and normalise an inbound webhook payload.

        Returns a list of normalised message dicts. Each dict has keys:
            from_number   : str   — sender phone (E.164 or similar)
            message_id    : str   — provider message ID (for deduplication)
            message_type  : str   — "text" | "image" | "document" | "location" | etc.
            text          : str   — extracted text body
            contact_name  : str   — sender display name (may be empty)
            raw           : dict  — original provider payload (for raw_payload storage)

        Must return [] (not raise) on invalid/unauthenticated payloads.
        Must NEVER log message content or personal data.
        """

    @abc.abstractmethod
    def normalize_delivery_status(self, *, raw_status: dict) -> str:
        """
        Map a provider-specific delivery status event to a canonical string.
        Returns one of: "sent" | "delivered" | "read" | "failed" | "deleted" | "unknown"
        """
