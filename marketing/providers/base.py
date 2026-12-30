"""
Base provider abstraction for ads platform metrics ingestion — Phase 21.

Design rules:
- Credentials are NEVER stored in DB rows; only an env-var key name (credential_reference) is stored.
- Providers must never log credential values.
- Missing or expired credentials raise ProviderAuthError.
- Providers return ProviderMetricsRow dataclass instances — no raw dicts in downstream code.
"""
from __future__ import annotations

import os
import logging
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from marketing.models import IntegrationConnection

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class ProviderError(Exception):
    """Generic provider failure."""


class ProviderAuthError(ProviderError):
    """Token expired, invalid credentials, or missing scopes."""


class ProviderRateLimitError(ProviderError):
    """Provider API rate limit hit; caller should back off."""


# ---------------------------------------------------------------------------
# Data transfer object
# ---------------------------------------------------------------------------

@dataclass
class ProviderMetricsRow:
    """
    Normalised single-day metrics for one provider campaign.

    All count fields default to None (= unavailable) rather than 0
    so that downstream code can distinguish "no data" from "measured zero".
    """
    report_date: date
    provider_account_id: str           # e.g. "act_123456789" (Meta) or "123-456-7890" (Google)
    provider_campaign_id: str          # External campaign ID
    impressions: int | None = None
    reach: int | None = None
    clicks: int | None = None
    spend: Decimal | None = None       # In provider currency (usually INR for Indian accounts)
    video_views: int | None = None
    engagement: int | None = None
    raw_data: dict = field(default_factory=dict)   # Full provider response for audit


# ---------------------------------------------------------------------------
# Abstract base
# ---------------------------------------------------------------------------

class BaseAdsProvider:
    """
    Abstract base class for ads platform providers.

    Subclasses must implement:
        PLATFORM: str                   — matches IntegrationConnection.platform
        fetch_metrics(...)              — return list[ProviderMetricsRow]
        validate_credentials(...)       — return bool (no side-effects on DB)

    Credential lookup:
        The integration's credential_reference field stores a *prefix* that is
        used to build env-var names.  For example, if credential_reference = "META"
        then get_credential("ACCESS_TOKEN") reads os.environ["META_ACCESS_TOKEN"].
        This keeps actual secret values out of every layer except the OS environment.
    """

    PLATFORM: str = ""   # must be overridden

    def __init__(self, integration: "IntegrationConnection") -> None:
        if not self.PLATFORM:
            raise NotImplementedError("Subclasses must set PLATFORM")
        self.integration = integration
        self._prefix = (integration.credential_reference or self.PLATFORM.upper()).upper()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def fetch_metrics(
        self,
        provider_campaign_id: str,
        date_from: date,
        date_to: date,
    ) -> list[ProviderMetricsRow]:
        """
        Fetch daily metrics for the given campaign over [date_from, date_to].

        Returns a list of ProviderMetricsRow, one per day with available data.
        Raises ProviderAuthError, ProviderRateLimitError, or ProviderError on failure.
        Must never return invented/fabricated data.
        """
        raise NotImplementedError

    def validate_credentials(self) -> bool:
        """
        Perform a lightweight API call to verify the credentials are valid.
        Returns True if valid, False if invalid/missing.
        Does NOT update the IntegrationConnection — caller does that.
        """
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Credential helpers
    # ------------------------------------------------------------------

    def get_credential(self, key: str) -> str:
        """
        Read a credential value from an environment variable.
        Env var name = f"{self._prefix}_{key}".upper()
        Raises ProviderAuthError if the env var is missing or empty.
        Never logs the value.
        """
        env_key = f"{self._prefix}_{key}".upper()
        value = os.environ.get(env_key, "").strip()
        if not value:
            raise ProviderAuthError(
                f"Missing credential: env var '{env_key}' is not set. "
                f"Set it in your environment or .env file before syncing."
            )
        return value

    def has_credential(self, key: str) -> bool:
        """Return True if the credential env var exists and is non-empty."""
        env_key = f"{self._prefix}_{key}".upper()
        return bool(os.environ.get(env_key, "").strip())

    # ------------------------------------------------------------------
    # Helpers for subclasses
    # ------------------------------------------------------------------

    @staticmethod
    def _safe_int(value) -> int | None:
        """Convert a value to int, returning None on failure."""
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _safe_decimal(value) -> Decimal | None:
        """Convert a value to Decimal, returning None on failure."""
        if value is None:
            return None
        try:
            return Decimal(str(value))
        except Exception:
            return None

