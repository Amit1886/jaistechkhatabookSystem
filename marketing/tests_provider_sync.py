"""
Phase 21 — Provider Sync Tests
Tests for Meta Ads and Google Ads provider metrics ingestion.
All external HTTP calls are mocked — no real API credentials needed.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase

from marketing.models import Campaign, CampaignMetrics, IntegrationConnection
from marketing.providers.base import (
    BaseAdsProvider,
    ProviderAuthError,
    ProviderError,
    ProviderMetricsRow,
    ProviderRateLimitError,
)
from marketing.providers.meta_ads import MetaAdsProvider
from marketing.providers.google_ads import GoogleAdsProvider
from marketing.sync_service import (
    SyncResult,
    get_provider_campaign_id,
    record_sync_status,
    sync_campaign_metrics,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_company(name="TestCo"):
    from core_settings.models import CompanySettings
    import uuid
    co, _ = CompanySettings.objects.get_or_create(
        company_name=name,
        defaults={
            "mobile": f"99{uuid.uuid4().int % 100000000:08d}",
            "email": f"test_{uuid.uuid4().hex[:8]}@example.com",
        },
    )
    return co


def _make_integration(company, platform="meta", status="connected", meta=None):
    conn, _ = IntegrationConnection.objects.update_or_create(
        company=company,
        platform=platform,
        defaults={
            "status": status,
            "credential_reference": "GOOGLE_ADS" if platform in ("google", "google_ads", "youtube") else platform.upper(),
            "metadata": meta or {"ad_account_id": "123456789"},
        },
    )
    return conn


def _make_campaign(company, channel="facebook", name="Test Campaign"):
    from decimal import Decimal
    camp, _ = Campaign.objects.get_or_create(
        name=name,
        company=company,
        defaults={
            "channel": channel,
            "status": Campaign.Status.RUNNING,
            "budget_spent": Decimal("0.00"),
        },
    )
    return camp


def _make_integration_response(data_items, next_url=None):
    """Build a fake Meta Graph API paginated response."""
    resp = MagicMock()
    resp.status_code = 200
    body = {"data": data_items}
    if next_url:
        body["paging"] = {"next": next_url}
    resp.json.return_value = body
    return resp


# ---------------------------------------------------------------------------
# Base provider tests
# ---------------------------------------------------------------------------

class TestBaseProvider(TestCase):

    def test_platform_required(self):
        """BaseAdsProvider raises NotImplementedError if PLATFORM not set."""
        integration = MagicMock()
        integration.credential_reference = "TEST"
        with self.assertRaises(NotImplementedError):
            BaseAdsProvider(integration)

    def test_get_credential_reads_env(self):
        """get_credential reads from env var using prefix."""
        import os
        integration = MagicMock()
        integration.credential_reference = "MYTEST"

        class ConcreteProvider(BaseAdsProvider):
            PLATFORM = "test"
            def fetch_metrics(self, *a, **k): pass
            def validate_credentials(self): pass

        provider = ConcreteProvider(integration)
        with patch.dict(os.environ, {"MYTEST_SECRET": "my_value"}):
            self.assertEqual(provider.get_credential("SECRET"), "my_value")

    def test_get_credential_raises_on_missing(self):
        """get_credential raises ProviderAuthError when env var is missing."""
        import os
        integration = MagicMock()
        integration.credential_reference = "MYTEST"

        class ConcreteProvider(BaseAdsProvider):
            PLATFORM = "test"
            def fetch_metrics(self, *a, **k): pass
            def validate_credentials(self): pass

        provider = ConcreteProvider(integration)
        # Ensure env var is definitely not set
        env_without_key = {k: v for k, v in os.environ.items() if k != "MYTEST_MISSING_KEY"}
        with patch.dict(os.environ, env_without_key, clear=True):
            with self.assertRaises(ProviderAuthError):
                provider.get_credential("MISSING_KEY")


# ---------------------------------------------------------------------------
# Meta Ads Provider
# ---------------------------------------------------------------------------

class TestMetaAdsProvider(TestCase):

    def setUp(self):
        self.company = _make_company("MetaTestCo")
        self.integration = _make_integration(
            self.company, platform="meta", meta={"ad_account_id": "111222333"}
        )
        self.provider = MetaAdsProvider(self.integration)

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_validate_credentials_ok(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"id": "12345"}
        mock_get.return_value = mock_resp

        result = self.provider.validate_credentials()
        self.assertTrue(result)
        mock_get.assert_called_once()

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "expired_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_validate_credentials_expired_token(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 400
        mock_resp.json.return_value = {
            "error": {"code": 190, "message": "Invalid OAuth access token."}
        }
        mock_get.return_value = mock_resp

        result = self.provider.validate_credentials()
        self.assertFalse(result)

    def test_validate_credentials_missing_token(self):
        """Returns False (not raise) if ACCESS_TOKEN env var missing."""
        import os
        env_without_token = {k: v for k, v in os.environ.items() if k != "META_ACCESS_TOKEN"}
        with patch.dict(os.environ, env_without_token, clear=True):
            result = self.provider.validate_credentials()
        self.assertFalse(result)

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_fetch_metrics_creates_rows(self, mock_get):
        """Fetch returns ProviderMetricsRow per insight item."""
        insight_item = {
            "date_start": "2024-01-10",
            "date_stop": "2024-01-10",
            "impressions": "1500",
            "reach": "1000",
            "clicks": "75",
            "spend": "250.50",
            "video_p100_watched_actions": [{"action_type": "video_view", "value": "30"}],
            "actions": [{"action_type": "post_engagement", "value": "90"}],
        }
        mock_get.side_effect = [
            _make_integration_response([insight_item]),
        ]

        rows = self.provider.fetch_metrics("camp_999", date(2024, 1, 10), date(2024, 1, 10))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertIsInstance(row, ProviderMetricsRow)
        self.assertEqual(row.impressions, 1500)
        self.assertEqual(row.reach, 1000)
        self.assertEqual(row.clicks, 75)
        self.assertEqual(row.spend, Decimal("250.50"))
        self.assertEqual(row.video_views, 30)
        self.assertEqual(row.engagement, 90)
        self.assertEqual(row.report_date, date(2024, 1, 10))

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_meta_pagination_fetches_all_pages(self, mock_get):
        """Provider follows cursor paging and fetches all pages."""
        item1 = {
            "date_start": "2024-01-10", "date_stop": "2024-01-10",
            "impressions": "500", "reach": None, "clicks": "20", "spend": "50",
        }
        item2 = {
            "date_start": "2024-01-11", "date_stop": "2024-01-11",
            "impressions": "600", "reach": None, "clicks": "25", "spend": "60",
        }
        # Page 1 has a next_url, page 2 has no next
        mock_get.side_effect = [
            _make_integration_response([item1], next_url="https://graph.facebook.com/page2"),
            _make_integration_response([item2]),
        ]

        rows = self.provider.fetch_metrics("camp_999", date(2024, 1, 10), date(2024, 1, 11))
        self.assertEqual(len(rows), 2)
        self.assertEqual(mock_get.call_count, 2)

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_meta_auth_error_raises_ProviderAuthError(self, mock_get):
        """Graph API auth error (code=190) raises ProviderAuthError."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "error": {"code": 190, "message": "Token expired"}
        }
        mock_get.return_value = mock_resp

        with self.assertRaises(ProviderAuthError):
            self.provider.fetch_metrics("camp_999", date(2024, 1, 1), date(2024, 1, 1))

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.time.sleep")
    @patch("marketing.providers.meta_ads.requests.get")
    def test_meta_rate_limit_retries_then_raises(self, mock_get, mock_sleep):
        """Rate limit (code=17) triggers retries then raises ProviderRateLimitError."""
        rate_limit_resp = MagicMock()
        rate_limit_resp.status_code = 400
        rate_limit_resp.json.return_value = {"error": {"code": 17, "message": "Rate limit"}}
        mock_get.return_value = rate_limit_resp

        with self.assertRaises(ProviderRateLimitError):
            self.provider.fetch_metrics("camp_999", date(2024, 1, 1), date(2024, 1, 1))

        # Should have retried max_retries times
        self.assertGreater(mock_get.call_count, 1)

    def test_meta_missing_ad_account_raises(self):
        """fetch_metrics raises ProviderError if ad_account_id not in metadata."""
        integration = MagicMock()
        integration.credential_reference = "META"
        integration.metadata = {}   # no ad_account_id
        provider = MetaAdsProvider(integration)
        with self.assertRaises(ProviderError):
            provider.fetch_metrics("camp_999", date(2024, 1, 1), date(2024, 1, 1))


# ---------------------------------------------------------------------------
# Google Ads Provider
# ---------------------------------------------------------------------------

class TestGoogleAdsProvider(TestCase):

    def setUp(self):
        self.company = _make_company("GoogleTestCo")
        self.integration = _make_integration(
            self.company, platform="google", meta={"customer_id": "1234567890"}
        )
        self.provider = GoogleAdsProvider(self.integration)

    @patch.dict("os.environ", {
        "GOOGLE_ADS_CLIENT_ID": "cid",
        "GOOGLE_ADS_CLIENT_SECRET": "csec",
        "GOOGLE_ADS_REFRESH_TOKEN": "rtoken",
    })
    @patch("marketing.providers.google_ads.requests.post")
    def test_validate_credentials_ok(self, mock_post):
        token_resp = MagicMock()
        token_resp.status_code = 200
        token_resp.json.return_value = {"access_token": "fake_access"}
        mock_post.return_value = token_resp

        result = self.provider.validate_credentials()
        self.assertTrue(result)

    @patch.dict("os.environ", {
        "GOOGLE_ADS_CLIENT_ID": "cid",
        "GOOGLE_ADS_CLIENT_SECRET": "csec",
        "GOOGLE_ADS_REFRESH_TOKEN": "bad_token",
    })
    @patch("marketing.providers.google_ads.requests.post")
    def test_validate_credentials_invalid_grant(self, mock_post):
        token_resp = MagicMock()
        token_resp.status_code = 400
        token_resp.json.return_value = {"error": "invalid_grant"}
        token_resp.content = b"err"
        mock_post.return_value = token_resp

        result = self.provider.validate_credentials()
        self.assertFalse(result)

    @patch.dict("os.environ", {
        "GOOGLE_ADS_CLIENT_ID": "cid",
        "GOOGLE_ADS_CLIENT_SECRET": "csec",
        "GOOGLE_ADS_REFRESH_TOKEN": "rtoken",
        "GOOGLE_ADS_DEVELOPER_TOKEN": "devtoken",
    })
    @patch("marketing.providers.google_ads.requests.post")
    def test_fetch_metrics_creates_rows(self, mock_post):
        """GAQL result is parsed into ProviderMetricsRow with cost_micros conversion."""
        token_resp = MagicMock()
        token_resp.status_code = 200
        token_resp.json.return_value = {"access_token": "fake_access"}

        gaql_resp = MagicMock()
        gaql_resp.status_code = 200
        gaql_resp.json.return_value = {
            "results": [
                {
                    "campaign": {"id": "camp_g1"},
                    "metrics": {
                        "impressions": "2000",
                        "clicks": "100",
                        "costMicros": "50000000",   # = Rs. 50
                        "videoViews": "15",
                        "engagements": "200",
                    },
                    "segments": {"date": "2024-01-15"},
                }
            ]
        }
        mock_post.side_effect = [token_resp, gaql_resp]

        rows = self.provider.fetch_metrics("camp_g1", date(2024, 1, 15), date(2024, 1, 15))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.impressions, 2000)
        self.assertEqual(row.clicks, 100)
        self.assertEqual(row.spend, Decimal("50"))   # 50_000_000 / 1_000_000
        self.assertEqual(row.video_views, 15)
        self.assertEqual(row.engagement, 200)
        self.assertIsNone(row.reach)   # Google Ads does not provide reach

    def test_google_cost_micros_conversion_exact(self):
        """_parse_result converts cost_micros to exact Decimal spend."""
        result_row = {
            "metrics": {"costMicros": "1234567", "impressions": "100", "clicks": "5"},
            "segments": {"date": "2024-01-01"},
        }
        row = self.provider._parse_result(result_row, "camp_x")
        self.assertEqual(row.spend, Decimal("1234567") / Decimal("1000000"))

    def test_google_missing_customer_id_raises(self):
        integration = MagicMock()
        integration.credential_reference = "GOOGLE_ADS"
        integration.metadata = {}
        provider = GoogleAdsProvider(integration)
        with self.assertRaises(ProviderError):
            provider.fetch_metrics("camp_g1", date(2024, 1, 1), date(2024, 1, 1))


# ---------------------------------------------------------------------------
# Sync service — idempotency & tenant isolation
# ---------------------------------------------------------------------------

class TestSyncService(TestCase):

    def setUp(self):
        self.company_a = _make_company("CompanyA_Sync")
        self.company_b = _make_company("CompanyB_Sync")
        self.integration_a = _make_integration(
            self.company_a, platform="meta", meta={"ad_account_id": "AAA"}
        )
        self.campaign_a = _make_campaign(self.company_a, channel="facebook", name="CampA")
        self.campaign_a.metadata = {"provider_campaign_id": "fb_camp_A"}
        self.campaign_a.save()

    def test_get_provider_campaign_id_returns_none_if_missing(self):
        camp = _make_campaign(self.company_b, name="NoPIDCamp")
        # No metadata set
        pid = get_provider_campaign_id(camp)
        self.assertIsNone(pid)

    def test_get_provider_campaign_id_returns_value(self):
        pid = get_provider_campaign_id(self.campaign_a)
        self.assertEqual(pid, "fb_camp_A")

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_sync_creates_metrics_row(self, mock_get):
        """sync_campaign_metrics creates a CampaignMetrics row on success."""
        item = {
            "date_start": "2024-02-01",
            "impressions": "1000",
            "reach": "800",
            "clicks": "50",
            "spend": "100.00",
        }
        mock_get.return_value = _make_integration_response([item])

        result = sync_campaign_metrics(
            self.campaign_a, date(2024, 2, 1), date(2024, 2, 1)
        )
        self.assertTrue(result.success)
        self.assertEqual(result.synced_rows, 1)
        self.assertEqual(result.skipped_rows, 0)
        self.assertEqual(len(result.errors), 0)

        metric = CampaignMetrics.objects.get(
            campaign=self.campaign_a,
            date=date(2024, 2, 1),
        )
        self.assertEqual(metric.impressions, 1000)
        self.assertEqual(metric.clicks, 50)

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "fake_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_sync_idempotent_no_duplicate(self, mock_get):
        """Running sync twice for the same campaign+date does not create duplicate rows."""
        item = {
            "date_start": "2024-02-05",
            "impressions": "500",
            "clicks": "25",
            "spend": "50.00",
        }
        mock_get.return_value = _make_integration_response([item])

        sync_campaign_metrics(self.campaign_a, date(2024, 2, 5), date(2024, 2, 5))

        # Run again with updated numbers
        item["impressions"] = "600"
        mock_get.return_value = _make_integration_response([item])
        sync_campaign_metrics(self.campaign_a, date(2024, 2, 5), date(2024, 2, 5))

        count = CampaignMetrics.objects.filter(
            campaign=self.campaign_a, date=date(2024, 2, 5)
        ).count()
        self.assertEqual(count, 1)   # exactly one row, not two

        # Second run should have updated impressions
        metric = CampaignMetrics.objects.get(campaign=self.campaign_a, date=date(2024, 2, 5))
        self.assertEqual(metric.impressions, 600)

    def test_sync_skips_if_no_provider_campaign_id(self):
        """sync returns an error result if provider_campaign_id is missing."""
        camp = _make_campaign(self.company_a, name="NoPidCamp2")
        # No metadata
        result = sync_campaign_metrics(camp, date(2024, 2, 1), date(2024, 2, 1))
        self.assertFalse(result.success)
        self.assertGreater(len(result.errors), 0)
        self.assertIn("provider_campaign_id", result.errors[0])

    def test_sync_skips_if_no_integration_connection(self):
        """sync returns an error result if no IntegrationConnection for channel."""
        camp = _make_campaign(self.company_b, channel="facebook", name="NoConnCamp")
        camp.metadata = {"provider_campaign_id": "fb_xxx"}
        camp.save()
        # company_b has no IntegrationConnection
        result = sync_campaign_metrics(camp, date(2024, 2, 1), date(2024, 2, 1))
        self.assertFalse(result.success)
        self.assertGreater(len(result.errors), 0)


class TestSyncTenantIsolation(TestCase):
    """Tenant A data cannot be synced via Tenant B's integration."""

    def setUp(self):
        self.company_a = _make_company("IsoCompanyA")
        self.company_b = _make_company("IsoCompanyB")

        # Only company_a has an integration
        self.integration_a = _make_integration(
            self.company_a, platform="meta", meta={"ad_account_id": "AAAA"}
        )
        # campaign_b belongs to company_b
        self.campaign_b = _make_campaign(self.company_b, channel="facebook", name="IsolatedCampB")
        self.campaign_b.metadata = {"provider_campaign_id": "fb_B"}
        self.campaign_b.save()

    def test_tenant_b_campaign_cannot_use_tenant_a_integration(self):
        """
        sync_campaign_metrics for company_b campaign must fail with an error
        because company_b has no IntegrationConnection — it must not use company_a's.
        """
        result = sync_campaign_metrics(
            self.campaign_b, date(2024, 3, 1), date(2024, 3, 1)
        )
        self.assertFalse(result.success)
        # No CampaignMetrics should be created for company_b's campaign
        self.assertEqual(
            CampaignMetrics.objects.filter(campaign=self.campaign_b).count(), 0
        )

    def test_tenant_b_metrics_not_in_tenant_a_qs(self):
        """CampaignMetrics for company_b are never visible when filtering by company_a."""
        # Create a metrics row directly for company_b campaign
        camp_b2 = _make_campaign(self.company_b, name="IsoB2")
        CampaignMetrics.objects.create(
            campaign=camp_b2,
            date=date(2024, 3, 1),
            platform_account="meta:BBBB",
            impressions=9999,
        )

        # Querying metrics for company_a campaigns must not include company_b rows
        company_a_campaign_ids = Campaign.objects.filter(company=self.company_a).values_list("id", flat=True)
        tenant_a_metrics = CampaignMetrics.objects.filter(campaign_id__in=company_a_campaign_ids)
        self.assertEqual(tenant_a_metrics.filter(impressions=9999).count(), 0)


class TestAuthErrorSetsTokenExpired(TestCase):
    """Auth failure during sync updates IntegrationConnection.status to token_expired."""

    def setUp(self):
        self.company = _make_company("AuthErrCo")
        self.integration = _make_integration(
            self.company, platform="meta", status="connected", meta={"ad_account_id": "AUTH"}
        )
        self.campaign = _make_campaign(self.company, channel="facebook", name="AuthErrCamp")
        self.campaign.metadata = {"provider_campaign_id": "fb_auth_err"}
        self.campaign.save()

    @patch.dict("os.environ", {"META_ACCESS_TOKEN": "expired_token"})
    @patch("marketing.providers.meta_ads.requests.get")
    def test_auth_error_sets_integration_token_expired(self, mock_get):
        # First call = _get_with_retry (non-200 causing auth error)
        auth_err_resp = MagicMock()
        auth_err_resp.status_code = 200
        auth_err_resp.json.return_value = {
            "error": {"code": 190, "message": "Token expired"}
        }
        mock_get.return_value = auth_err_resp

        result = sync_campaign_metrics(
            self.campaign, date(2024, 4, 1), date(2024, 4, 1)
        )

        self.assertFalse(result.success)
        self.integration.refresh_from_db()
        self.assertEqual(self.integration.status, "token_expired")


class TestRecordSyncStatus(TestCase):

    def test_record_sync_status_success(self):
        company = _make_company("SyncStatusCo")
        conn = _make_integration(company, platform="google")
        record_sync_status(conn, success=True)
        conn.refresh_from_db()
        self.assertIsNotNone(conn.last_synced_at)
        self.assertEqual(conn.last_error, "")

    def test_record_sync_status_failure(self):
        company = _make_company("SyncStatusCo2")
        conn = _make_integration(company, platform="google")
        record_sync_status(conn, success=False, error="Token expired")
        conn.refresh_from_db()
        self.assertEqual(conn.last_error, "Token expired")

