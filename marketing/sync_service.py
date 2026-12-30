"""
Metrics sync service — Phase 21.

Orchestrates provider selection, metrics fetching, and idempotent upsert
into CampaignMetrics.  Never zeroes out existing data on provider failure.

Public API:
    sync_campaign_metrics(campaign, date_from, date_to) -> SyncResult
    get_provider_campaign_id(campaign) -> str | None
    record_sync_status(integration, success, error) -> None
    get_provider_for_campaign(campaign) -> BaseAdsProvider | None
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING

from .providers.base import BaseAdsProvider, ProviderAuthError, ProviderError, ProviderRateLimitError
from .providers.meta_ads import MetaAdsProvider
from .providers.google_ads import GoogleAdsProvider

if TYPE_CHECKING:
    from .models import Campaign, IntegrationConnection

logger = logging.getLogger(__name__)

# Map campaign channel → provider class
_CHANNEL_PROVIDER_MAP: dict[str, type[BaseAdsProvider]] = {
    "facebook":  MetaAdsProvider,
    "instagram": MetaAdsProvider,
    "meta":      MetaAdsProvider,
    "google":    GoogleAdsProvider,
    "youtube":   GoogleAdsProvider,
}


# ---------------------------------------------------------------------------
# Return type
# ---------------------------------------------------------------------------

@dataclass
class SyncResult:
    campaign_id: int
    synced_rows: int = 0
    skipped_rows: int = 0
    errors: list[str] = field(default_factory=list)
    provider_name: str = ""
    success: bool = False


# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

def get_provider_campaign_id(campaign: "Campaign") -> str | None:
    """
    Read the external provider campaign ID from campaign.metadata.
    Returns None if not configured — callers must NOT guess a mapping.
    """
    meta = campaign.metadata or {}
    return meta.get("provider_campaign_id") or None


def get_provider_for_campaign(campaign: "Campaign") -> "BaseAdsProvider | None":
    """
    Return an initialised provider for the campaign's channel, or None
    if no matching IntegrationConnection or provider class exists.
    """
    from .models import IntegrationConnection

    channel = (campaign.channel or "").lower()
    provider_cls = _CHANNEL_PROVIDER_MAP.get(channel)
    if not provider_cls:
        logger.debug(
            "No provider for channel '%s' on campaign %s", channel, campaign.id
        )
        return None

    platform = provider_cls.PLATFORM
    try:
        integration = IntegrationConnection.objects.get(
            company=campaign.company,
            platform=platform,
            status="connected",
        )
    except IntegrationConnection.DoesNotExist:
        logger.info(
            "No active IntegrationConnection for platform '%s', company %s",
            platform, campaign.company_id,
        )
        return None

    return provider_cls(integration)


def sync_campaign_metrics(
    campaign: "Campaign",
    date_from: date,
    date_to: date,
) -> SyncResult:
    """
    Idempotent metrics sync for a single campaign.

    Steps:
    1. Resolve provider from campaign.channel.
    2. Read provider_campaign_id from campaign.metadata.
    3. Fetch metrics rows from provider.
    4. Upsert each row into CampaignMetrics (update_or_create on campaign/date/platform_account).
    5. Never zero out existing metrics on provider failure.
    6. Record sync status on IntegrationConnection.
    7. Return SyncResult with counts and any errors.
    """
    from .models import CampaignMetrics, IntegrationConnection

    result = SyncResult(campaign_id=campaign.id)

    provider = get_provider_for_campaign(campaign)
    if provider is None:
        result.errors.append(
            f"No active provider for channel '{campaign.channel}'. "
            "Configure an IntegrationConnection with status='connected'."
        )
        return result

    result.provider_name = provider.PLATFORM

    provider_campaign_id = get_provider_campaign_id(campaign)
    if not provider_campaign_id:
        result.errors.append(
            f"campaign.metadata['provider_campaign_id'] is not set for campaign {campaign.id}. "
            "Map this campaign to its provider ID before syncing."
        )
        return result

    # Get integration for status recording
    try:
        integration = IntegrationConnection.objects.get(
            company=campaign.company,
            platform=provider.PLATFORM,
        )
    except IntegrationConnection.DoesNotExist:
        integration = None

    try:
        rows = provider.fetch_metrics(provider_campaign_id, date_from, date_to)
    except ProviderAuthError as exc:
        error_msg = f"Auth error from {provider.PLATFORM}: {exc}"
        logger.warning(error_msg)
        if integration:
            record_sync_status(integration, success=False, error=str(exc))
            integration.status = "token_expired"
            integration.save(update_fields=["status", "last_error", "last_synced_at"])
        result.errors.append(error_msg)
        return result
    except ProviderRateLimitError as exc:
        error_msg = f"Rate limit from {provider.PLATFORM}: {exc}"
        logger.warning(error_msg)
        if integration:
            record_sync_status(integration, success=False, error=str(exc))
        result.errors.append(error_msg)
        return result
    except ProviderError as exc:
        error_msg = f"Provider error from {provider.PLATFORM}: {exc}"
        logger.error(error_msg)
        if integration:
            record_sync_status(integration, success=False, error=str(exc))
        result.errors.append(error_msg)
        return result

    # Upsert each row — idempotent via unique_together(campaign, date, platform_account)
    for row in rows:
        platform_account = row.provider_account_id
        update_fields: dict = {}

        if row.impressions is not None:
            update_fields["impressions"] = row.impressions
        if row.reach is not None:
            update_fields["reach"] = row.reach
        if row.clicks is not None:
            update_fields["clicks"] = row.clicks
        if row.spend is not None:
            update_fields["spend"] = row.spend
        if row.video_views is not None:
            update_fields["video_views"] = row.video_views
        if row.engagement is not None:
            update_fields["engagement"] = row.engagement

        update_fields["synced_at"] = datetime.now(timezone.utc)
        update_fields["raw_provider_data"] = row.raw_data

        try:
            _obj, created = CampaignMetrics.objects.update_or_create(
                campaign=campaign,
                date=row.report_date,
                platform_account=platform_account,
                defaults=update_fields,
            )
            if created:
                result.synced_rows += 1
            else:
                result.synced_rows += 1   # update also counts as synced
        except Exception as exc:
            error_msg = f"DB upsert failed for {row.report_date}: {exc}"
            logger.error(error_msg)
            result.skipped_rows += 1
            result.errors.append(error_msg)

    if integration:
        record_sync_status(integration, success=True)

    result.success = len(result.errors) == 0 or result.synced_rows > 0
    logger.info(
        "Sync complete: campaign %s, %d synced, %d skipped, %d errors",
        campaign.id, result.synced_rows, result.skipped_rows, len(result.errors),
    )
    return result


def record_sync_status(
    integration: "IntegrationConnection",
    success: bool,
    error: str = "",
) -> None:
    """Update last_synced_at and last_error on IntegrationConnection."""
    integration.last_synced_at = datetime.now(timezone.utc)
    integration.last_error = "" if success else error[:500]
    integration.save(update_fields=["last_synced_at", "last_error"])

