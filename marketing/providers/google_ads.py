"""
Google Ads REST API provider — Phase 21.

Uses Google Ads REST API (googleads.googleapis.com) with OAuth2 token refresh
via the `requests` library — no google-ads Python SDK dependency required.

Credential env vars (prefix from IntegrationConnection.credential_reference, default "GOOGLE_ADS"):
    GOOGLE_ADS_DEVELOPER_TOKEN     — required for all API calls
    GOOGLE_ADS_CLIENT_ID           — OAuth2 client ID
    GOOGLE_ADS_CLIENT_SECRET       — OAuth2 client secret
    GOOGLE_ADS_REFRESH_TOKEN       — OAuth2 refresh token (offline access)
    GOOGLE_ADS_LOGIN_CUSTOMER_ID   — MCC/Manager account ID (optional)
    (customer_id stored in IntegrationConnection.metadata["customer_id"])

GAQL query fetches per-day campaign metrics including:
    impressions, clicks, cost_micros → spend (÷ 1_000_000),
    video_views, engagements

cost_micros is always in the account's base currency (usually INR for Indian accounts).
"""
from __future__ import annotations

import logging
import time
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

import requests

from .base import (
    BaseAdsProvider,
    ProviderAuthError,
    ProviderError,
    ProviderMetricsRow,
    ProviderRateLimitError,
)

if TYPE_CHECKING:
    from marketing.models import IntegrationConnection

logger = logging.getLogger(__name__)

_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REST_BASE = "https://googleads.googleapis.com/v17"
_MAX_PAGES = 200


class GoogleAdsProvider(BaseAdsProvider):
    """Google Ads REST API v17 metrics provider."""

    PLATFORM = "google"

    def __init__(self, integration: "IntegrationConnection") -> None:
        super().__init__(integration)
        self._customer_id: str = (
            (integration.metadata or {}).get("customer_id", "")
            .replace("-", "")
            .strip()
        )

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def validate_credentials(self) -> bool:
        """Try refreshing the OAuth token to verify credentials. Returns True/False."""
        try:
            self._get_access_token()
            return True
        except ProviderAuthError:
            return False
        except Exception as exc:
            logger.warning("Google Ads credential check failed: %s", exc)
            return False

    def fetch_metrics(
        self,
        provider_campaign_id: str,
        date_from: date,
        date_to: date,
    ) -> list[ProviderMetricsRow]:
        """
        Execute a GAQL query via the Google Ads REST API searchStream endpoint.
        Returns daily ProviderMetricsRow instances for the given campaign.
        """
        if not self._customer_id:
            raise ProviderError(
                "Google Ads customer_id not configured in IntegrationConnection.metadata. "
                "Set 'customer_id' key before syncing."
            )

        access_token = self._get_access_token()
        developer_token = self.get_credential("DEVELOPER_TOKEN")
        login_customer_id = (
            self.get_credential("LOGIN_CUSTOMER_ID")
            if self.has_credential("LOGIN_CUSTOMER_ID")
            else None
        )

        gaql = self._build_gaql(provider_campaign_id, date_from, date_to)
        url = f"{_REST_BASE}/customers/{self._customer_id}/googleAds:searchStream"

        headers = {
            "Authorization": f"Bearer {access_token}",
            "developer-token": developer_token,
            "Content-Type": "application/json",
        }
        if login_customer_id:
            headers["login-customer-id"] = login_customer_id.replace("-", "")

        rows: list[ProviderMetricsRow] = []
        page_token: str | None = None
        pages_fetched = 0

        while pages_fetched < _MAX_PAGES:
            payload: dict = {"query": gaql}
            if page_token:
                payload["pageToken"] = page_token

            resp = self._post_with_retry(url, headers, payload)
            body = resp.json()

            # searchStream returns a JSON array at top level
            items = body if isinstance(body, list) else [body]
            for item in items:
                for result_row in item.get("results", []):
                    row = self._parse_result(result_row, provider_campaign_id)
                    rows.append(row)

            page_token = body.get("nextPageToken") if isinstance(body, dict) else None
            if not page_token:
                break
            pages_fetched += 1

        logger.info(
            "Google Ads: fetched %d rows for campaign %s (%s to %s)",
            len(rows), provider_campaign_id, date_from, date_to,
        )
        return rows

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_access_token(self) -> str:
        """Exchange the refresh token for a short-lived access token."""
        try:
            client_id = self.get_credential("CLIENT_ID")
            client_secret = self.get_credential("CLIENT_SECRET")
            refresh_token = self.get_credential("REFRESH_TOKEN")
        except ProviderAuthError:
            raise

        payload = {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        try:
            resp = requests.post(_TOKEN_URL, data=payload, timeout=15)
        except requests.RequestException as exc:
            raise ProviderError(f"Google OAuth token refresh network error: {exc}") from exc

        if resp.status_code != 200:
            body = resp.json() if resp.content else {}
            err = body.get("error", "unknown")
            if err in ("invalid_grant", "invalid_client", "unauthorized_client"):
                raise ProviderAuthError(
                    f"Google Ads OAuth refresh failed ({err}): check your CLIENT_ID, "
                    "CLIENT_SECRET, and REFRESH_TOKEN env vars."
                )
            raise ProviderError(f"Google OAuth error {resp.status_code}: {body}")

        return resp.json()["access_token"]

    def _build_gaql(
        self,
        provider_campaign_id: str,
        date_from: date,
        date_to: date,
    ) -> str:
        return (
            "SELECT "
            "  campaign.id, "
            "  metrics.impressions, "
            "  metrics.clicks, "
            "  metrics.cost_micros, "
            "  metrics.video_views, "
            "  metrics.engagements, "
            "  segments.date "
            "FROM campaign "
            f"WHERE campaign.id = '{provider_campaign_id}' "
            f"  AND segments.date BETWEEN '{date_from}' AND '{date_to}' "
            "ORDER BY segments.date ASC"
        )

    def _post_with_retry(
        self,
        url: str,
        headers: dict,
        payload: dict,
        max_retries: int = 3,
    ) -> requests.Response:
        """POST with exponential backoff on RESOURCE_EXHAUSTED."""
        delay = 30
        for attempt in range(max_retries + 1):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=30)
            except requests.RequestException as exc:
                raise ProviderError(f"Google Ads API network error: {exc}") from exc

            if resp.status_code == 200:
                return resp

            if resp.status_code == 429 or resp.status_code == 503:
                if attempt < max_retries:
                    logger.warning(
                        "Google Ads rate limit/unavailable (HTTP %s). Backing off %ss.",
                        resp.status_code, delay,
                    )
                    time.sleep(delay)
                    delay = min(delay * 2, 600)
                    continue
                raise ProviderRateLimitError(
                    f"Google Ads API rate limit after {max_retries} retries."
                )

            if resp.status_code == 401:
                raise ProviderAuthError(
                    "Google Ads API: 401 Unauthorized. Refresh token may be expired."
                )

            try:
                body = resp.json()
            except Exception:
                body = {}
            raise ProviderError(
                f"Google Ads API HTTP {resp.status_code}: {body}"
            )
        raise ProviderError("Google Ads API: exhausted retries.")

    def _parse_result(self, result_row: dict, provider_campaign_id: str) -> ProviderMetricsRow:
        """Parse a GAQL result row into a ProviderMetricsRow."""
        from datetime import date as date_cls

        metrics = result_row.get("metrics", {})
        segments = result_row.get("segments", {})

        report_date_str = segments.get("date", "")
        try:
            report_date = date_cls.fromisoformat(report_date_str)
        except ValueError:
            report_date = date_cls.today()

        # cost_micros → spend: divide by 1,000,000
        cost_micros = self._safe_int(metrics.get("costMicros"))
        spend = Decimal(cost_micros) / Decimal("1000000") if cost_micros is not None else None

        return ProviderMetricsRow(
            report_date=report_date,
            provider_account_id=f"google:{self._customer_id}",
            provider_campaign_id=provider_campaign_id,
            impressions=self._safe_int(metrics.get("impressions")),
            reach=None,     # Google Ads does not expose reach in standard GAQL
            clicks=self._safe_int(metrics.get("clicks")),
            spend=spend,
            video_views=self._safe_int(metrics.get("videoViews")),
            engagement=self._safe_int(metrics.get("engagements")),
            raw_data=result_row,
        )

