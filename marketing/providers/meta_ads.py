"""
Meta Marketing API v20.0 provider — Phase 21.

Uses Graph API HTTP calls via `requests` (no facebook-business SDK dependency).
Endpoint: GET /{ad_account_id}/insights

Credential env vars (prefix from IntegrationConnection.credential_reference, default "META"):
    META_ACCESS_TOKEN     — long-lived user or system-user token
    (ad_account_id stored in IntegrationConnection.metadata["ad_account_id"])

Supported metrics (mapped to ProviderMetricsRow):
    impressions, reach, clicks, spend,
    video_p100_watched_actions → video_views,
    actions[action_type=post_engagement] → engagement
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

_GRAPH_BASE = "https://graph.facebook.com/v20.0"
_INSIGHTS_FIELDS = (
    "impressions,reach,clicks,spend,"
    "video_p100_watched_actions,actions,"
    "date_start,date_stop"
)
_MAX_PAGES = 200        # Safety cap on cursor pagination
_BACKOFF_SECONDS = 60   # Initial back-off on rate limit


class MetaAdsProvider(BaseAdsProvider):
    """Meta Marketing API v20.0 metrics provider."""

    PLATFORM = "meta"

    def __init__(self, integration: "IntegrationConnection") -> None:
        super().__init__(integration)
        self._ad_account_id: str = (integration.metadata or {}).get("ad_account_id", "")

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def validate_credentials(self) -> bool:
        """Call GET /me to verify token validity. Returns True/False."""
        try:
            token = self.get_credential("ACCESS_TOKEN")
        except ProviderAuthError:
            return False
        try:
            resp = requests.get(
                f"{_GRAPH_BASE}/me",
                params={"access_token": token, "fields": "id"},
                timeout=10,
            )
            if resp.status_code == 200:
                return True
            error = resp.json().get("error", {})
            code = error.get("code")
            if code in (190, 102, 467, 458):  # OAuth / token errors
                return False
            logger.warning("Meta /me returned unexpected status %s", resp.status_code)
            return False
        except requests.RequestException as exc:
            logger.warning("Meta credential check network error: %s", exc)
            return False

    def fetch_metrics(
        self,
        provider_campaign_id: str,
        date_from: date,
        date_to: date,
    ) -> list[ProviderMetricsRow]:
        """
        Fetch daily insights for one campaign via GET /act_{ad_account_id}/insights.
        Filters by campaign_id using filtering parameter.
        Handles cursor pagination and rate limits.
        """
        if not self._ad_account_id:
            raise ProviderError(
                "Meta ad_account_id not configured in IntegrationConnection.metadata. "
                "Set 'ad_account_id' key before syncing."
            )

        token = self.get_credential("ACCESS_TOKEN")
        account_ref = f"act_{self._ad_account_id.lstrip('act_')}"

        params = {
            "access_token": token,
            "fields": _INSIGHTS_FIELDS,
            "level": "campaign",
            "time_increment": 1,           # daily breakdown
            "time_range": f'{{"since":"{date_from}","until":"{date_to}"}}',
            "filtering": f'[{{"field":"campaign.id","operator":"EQUAL","value":"{provider_campaign_id}"}}]',
            "limit": 100,
        }

        rows: list[ProviderMetricsRow] = []
        url = f"{_GRAPH_BASE}/{account_ref}/insights"
        pages_fetched = 0

        while url and pages_fetched < _MAX_PAGES:
            resp = self._get_with_retry(url, params, token)
            data = resp.json()

            if "error" in data:
                self._handle_graph_error(data["error"])

            for item in data.get("data", []):
                row = self._parse_insight(item, account_ref, provider_campaign_id)
                rows.append(row)

            # Cursor pagination
            paging = data.get("paging", {})
            next_url = paging.get("next")
            url = next_url if next_url else None
            params = {}   # next URL already contains all params
            pages_fetched += 1

        logger.info(
            "Meta: fetched %d rows for campaign %s (%s to %s)",
            len(rows), provider_campaign_id, date_from, date_to,
        )
        return rows

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_with_retry(
        self,
        url: str,
        params: dict,
        token: str,
        max_retries: int = 3,
    ) -> requests.Response:
        """GET with exponential backoff on rate-limit errors."""
        delay = _BACKOFF_SECONDS
        for attempt in range(max_retries + 1):
            try:
                resp = requests.get(url, params=params if params else None, timeout=30)
            except requests.RequestException as exc:
                raise ProviderError(f"Meta API network error: {exc}") from exc

            if resp.status_code == 200:
                return resp

            if resp.status_code == 429 or resp.status_code == 400:
                try:
                    error_code = resp.json().get("error", {}).get("code")
                except Exception:
                    error_code = None
                if error_code in (17, 32, 613) or resp.status_code == 429:
                    if attempt < max_retries:
                        logger.warning(
                            "Meta rate limit hit (code=%s). Backing off %ss (attempt %d/%d).",
                            error_code, delay, attempt + 1, max_retries,
                        )
                        time.sleep(delay)
                        delay = min(delay * 2, 600)
                        continue
                    raise ProviderRateLimitError(
                        f"Meta API rate limit exceeded after {max_retries} retries."
                    )

            try:
                body = resp.json()
            except Exception:
                body = {}
            raise ProviderError(
                f"Meta API HTTP {resp.status_code}: {body.get('error', {}).get('message', resp.text[:200])}"
            )
        raise ProviderError("Meta API: exhausted retries.")

    def _handle_graph_error(self, error: dict) -> None:
        code = error.get("code")
        message = error.get("message", "Unknown Meta API error")
        if code in (190, 102, 467, 458, 200):
            raise ProviderAuthError(f"Meta auth error (code={code}): {message}")
        if code in (17, 32, 613):
            raise ProviderRateLimitError(f"Meta rate limit (code={code}): {message}")
        raise ProviderError(f"Meta API error (code={code}): {message}")

    def _parse_insight(
        self,
        item: dict,
        account_ref: str,
        provider_campaign_id: str,
    ) -> ProviderMetricsRow:
        """Parse a single insights API response item into a ProviderMetricsRow."""
        from datetime import date as date_cls

        report_date_str = item.get("date_start", "")
        try:
            report_date = date_cls.fromisoformat(report_date_str)
        except ValueError:
            report_date = date_cls.today()

        # video_p100_watched_actions is a list: [{action_type: "video_view", value: "..."}]
        video_views: int | None = None
        for entry in item.get("video_p100_watched_actions", []):
            if entry.get("action_type") == "video_view":
                video_views = self._safe_int(entry.get("value"))
                break

        # Engagement from actions list (post_engagement action type)
        engagement: int | None = None
        for entry in item.get("actions", []):
            if entry.get("action_type") == "post_engagement":
                engagement = self._safe_int(entry.get("value"))
                break

        return ProviderMetricsRow(
            report_date=report_date,
            provider_account_id=account_ref,
            provider_campaign_id=provider_campaign_id,
            impressions=self._safe_int(item.get("impressions")),
            reach=self._safe_int(item.get("reach")),
            clicks=self._safe_int(item.get("clicks")),
            spend=self._safe_decimal(item.get("spend")),
            video_views=video_views,
            engagement=engagement,
            raw_data=item,
        )

