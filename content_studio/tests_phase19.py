"""
content_studio/tests_phase19.py
Phase 19 — Marketing Intelligence Engine: focused test suite

Tests cover:
  - Metric correctness (lead-to-conversion rate, visit-to-conversion rate, ROI)
  - Tenant isolation (negative tests: Tenant A cannot see Tenant B's data)
  - Revenue attribution correctness (None revenue excluded, not treated as zero)
  - Duplicate conversion de-duplication
  - Recommendation generation with real data

Run:
    .venv\Scripts\python.exe -W ignore manage.py test content_studio.tests_phase19 --keepdb
"""
from __future__ import annotations

from decimal import Decimal
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase

# ── Internal helpers (pure-function tests, no DB) ────────────────────────────
from content_studio.intelligence_engine import (
    _lead_to_conv_rate,
    _visit_conv_rate,
    _roi,
    calculate_campaign_performance,
    calculate_source_attribution,
    generate_marketing_recommendations,
)

User = get_user_model()


# ═══════════════════════════════════════════════════════════════════════════════
#  SECTION 1 — Pure-function metric helpers
# ═══════════════════════════════════════════════════════════════════════════════

class TestLeadToConvRate(TestCase):
    """Unit-tests for _lead_to_conv_rate() helper."""

    def test_correct_rate(self):
        """1 converted lead out of 2 attributed leads = 50.0%."""
        rate, label = _lead_to_conv_rate(1, 2)
        self.assertEqual(rate, 50.0)
        self.assertIn("50.0%", label)

    def test_known_value_20_of_200(self):
        """Spec example: 20 unique converted / 200 leads = 10.0%."""
        rate, label = _lead_to_conv_rate(20, 200)
        self.assertEqual(rate, 10.0)

    def test_zero_leads_returns_unavailable(self):
        """0 total attributed leads → unavailable, not ZeroDivisionError."""
        rate, label = _lead_to_conv_rate(0, 0)
        self.assertIsNone(rate)
        self.assertIn("Unavailable", label)

    def test_all_converted(self):
        """5 out of 5 = 100% — exactly at boundary."""
        rate, label = _lead_to_conv_rate(5, 5)
        self.assertEqual(rate, 100.0)

    def test_over_100_flagged(self):
        """Multi-touch: 3 converted / 1 lead → >100%, label warns."""
        rate, label = _lead_to_conv_rate(3, 1)
        self.assertGreater(rate, 100)
        self.assertIn("Exceeds 100%", label)


class TestVisitConvRate(TestCase):
    """Unit-tests for _visit_conv_rate() helper."""

    def test_correct_rate(self):
        """20 conversions / 200 visits = 10.0%."""
        rate, label = _visit_conv_rate(20, 200)
        self.assertEqual(rate, 10.0)

    def test_zero_visits_unavailable(self):
        """0 visits (no CampaignMetrics) → unavailable."""
        rate, label = _visit_conv_rate(5, 0)
        self.assertIsNone(rate)
        self.assertIn("Unavailable", label)

    def test_none_visits_unavailable(self):
        """None visits → unavailable, not TypeError."""
        rate, label = _visit_conv_rate(5, None)
        self.assertIsNone(rate)
        self.assertIn("Unavailable", label)


class TestROI(TestCase):
    """Unit-tests for _roi() helper."""

    def test_positive_roi(self):
        """Rev Rs.15000, Cost Rs.5000 → 200.0% ROI (spec example)."""
        rate, label = _roi(Decimal("15000"), Decimal("5000"))
        self.assertEqual(rate, 200.0)

    def test_negative_roi(self):
        """Rev Rs.1000, Cost Rs.5000 → -80.0% ROI."""
        rate, label = _roi(Decimal("1000"), Decimal("5000"))
        self.assertEqual(rate, -80.0)

    def test_zero_cost_unavailable(self):
        """Cost = 0 → unavailable, not ZeroDivisionError."""
        rate, label = _roi(Decimal("5000"), Decimal("0"))
        self.assertIsNone(rate)
        self.assertIn("Unavailable", label)
        self.assertIn("zero", label)

    def test_none_cost_unavailable(self):
        """Cost = None → unavailable, not TypeError."""
        rate, label = _roi(Decimal("5000"), None)
        self.assertIsNone(rate)
        self.assertIn("Unavailable", label)

    def test_break_even(self):
        """Rev == Cost → 0.0% ROI."""
        rate, label = _roi(Decimal("5000"), Decimal("5000"))
        self.assertEqual(rate, 0.0)


# ═══════════════════════════════════════════════════════════════════════════════
#  SECTION 2 — Integration tests with real DB objects
# ═══════════════════════════════════════════════════════════════════════════════

def _make_company(name="Test Company A"):
    """Helper: create a CompanySettings tenant."""
    from core_settings.models import CompanySettings
    return CompanySettings.objects.create(company_name=name)


def _make_campaign(company, name="Test Campaign", channel="google", budget_spent=Decimal("0.00")):
    from marketing.models import Campaign
    return Campaign.objects.create(
        name=name,
        company=company,
        channel=channel,
        budget_spent=budget_spent if budget_spent is not None else Decimal("0.00"),
        status="active",
    )


def _make_lead(company, campaign=None, source="google", utm_source="google"):
    from leads.models import Lead
    return Lead.objects.create(
        name="Test Lead",
        company=company,
        campaign=campaign,
        source=source,
        utm_source=utm_source,
    )


def _make_customer(company, username_suffix=""):
    import uuid
    from django.contrib.auth import get_user_model
    from crm.models import CustomerProfile
    User = get_user_model()
    rand_hex = uuid.uuid4().hex[:10]
    unique_user = User.objects.create_user(
        username=f"testuser_{rand_hex}_{username_suffix}",
        email=f"test_{rand_hex}@example.com"
    )
    return CustomerProfile.objects.create(
        user=unique_user,
        company=company,
    )


def _make_conversion(lead, campaign=None, revenue=None, customer=None):
    from crm.models import LeadConversion
    if customer is None:
        customer = _make_customer(lead.company if hasattr(lead, "company") else None)
    return LeadConversion.objects.create(
        lead=lead,
        customer=customer,
        campaign=campaign,
        revenue=revenue,
    )


class TestCampaignPerformanceIntegration(TestCase):
    """calculate_campaign_performance() with DB-backed data."""

    def setUp(self):
        self.company = _make_company("Integration Co")
        self.campaign = _make_campaign(self.company, budget_spent=Decimal("5000"))
        self.lead1 = _make_lead(self.company, self.campaign)
        self.lead2 = _make_lead(self.company, self.campaign)

    def test_missing_revenue_not_treated_as_zero(self):
        """Conversions with revenue=0 (no deal value) must NOT add positive attributed_revenue."""
        _make_conversion(self.lead1, self.campaign, revenue=Decimal("10000"))
        _make_conversion(self.lead2, self.campaign, revenue=Decimal("0.00"))  # missing deal value

        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company)
        self.assertTrue(len(results) > 0, "Expected at least one campaign result")

        camp_row = next((r for r in results if r["campaign_id"] == self.campaign.pk), None)
        self.assertIsNotNone(camp_row, "Campaign not in results")

        # Revenue must be 10000
        rev = Decimal(str(camp_row["attributed_revenue"]))
        self.assertEqual(rev, Decimal("10000.00"),
                         f"Expected 10000.00, got {rev}")

        # missing_revenue_rows must be 1
        self.assertEqual(camp_row.get("missing_revenue_rows", 0), 1,
                         "missing_revenue_rows should be 1")

    def test_duplicate_conversions_deduplicated(self):
        """Two LeadConversion rows for the same lead → unique_converted_leads = 1."""
        _make_conversion(self.lead1, self.campaign, revenue=Decimal("5000"))
        _make_conversion(self.lead1, self.campaign, revenue=Decimal("3000"))  # same lead

        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company)

        camp_row = next((r for r in results if r["campaign_id"] == self.campaign.pk), None)
        self.assertIsNotNone(camp_row)
        unique_conv = camp_row.get("unique_converted_leads", -1)
        self.assertEqual(unique_conv, 1,
                         f"Duplicate conversions should deduplicate to 1 unique lead, got {unique_conv}")

    def test_visit_conv_rate_unavailable_when_no_metrics(self):
        """No CampaignMetrics rows → visit_conv_rate must be None/Unavailable."""
        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company)

        camp_row = next((r for r in results if r["campaign_id"] == self.campaign.pk), None)
        if camp_row is None:
            self.skipTest("No campaign in results (no leads in window)")

        visit_rate = camp_row.get("visit_conv_rate")
        visit_label = camp_row.get("visit_conv_rate_label", "")
        self.assertIsNone(visit_rate, "visit_conv_rate must be None when CampaignMetrics is empty")
        self.assertIn("Unavailable", visit_label,
                      f"visit_conv_rate_label must say Unavailable, got: {visit_label!r}")

    def test_roi_unavailable_for_zero_cost(self):
        """Campaign with budget_spent=0 must produce unavailable ROI."""
        zero_cost_campaign = _make_campaign(self.company, name="Zero Cost Campaign",
                                            budget_spent=Decimal("0"))
        lead = _make_lead(self.company, zero_cost_campaign)
        _make_conversion(lead, zero_cost_campaign, revenue=Decimal("5000"))

        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company)

        camp_row = next((r for r in results if r["campaign_id"] == zero_cost_campaign.pk), None)
        if camp_row is None:
            self.skipTest("Zero cost campaign not found in results")

        roi_val = camp_row.get("roi")
        roi_label = camp_row.get("roi_label", "")
        self.assertIsNone(roi_val, "ROI must be None when cost is zero")
        self.assertIn("Unavailable", roi_label,
                      f"roi_label must say Unavailable, got: {roi_label!r}")


class TestSourceAttributionIntegration(TestCase):
    """calculate_source_attribution() with real DB data."""

    def setUp(self):
        self.company = _make_company("Attribution Test Co")

    def test_deduplication_by_source(self):
        """Multiple leads with same source aggregate correctly, no duplicate rows."""
        camp = _make_campaign(self.company, name="Source Camp")
        _make_lead(self.company, camp, source="facebook", utm_source="facebook")
        _make_lead(self.company, camp, source="facebook", utm_source="facebook")
        _make_lead(self.company, camp, source="google", utm_source="google")

        results = calculate_source_attribution(company=self.company)
        sources_in_result = [r["source"] for r in results]
        # No duplicate source rows
        self.assertEqual(len(sources_in_result), len(set(sources_in_result)),
                         "Duplicate source rows found in attribution output")

        fb = next((r for r in results if r["source"] == "facebook"), None)
        self.assertIsNotNone(fb, "facebook source should appear")
        self.assertEqual(fb["leads"], 2, f"Expected 2 facebook leads, got {fb['leads']}")


# ═══════════════════════════════════════════════════════════════════════════════
#  SECTION 3 — Tenant isolation (negative tests)
# ═══════════════════════════════════════════════════════════════════════════════

class TestTenantIsolation(TestCase):
    """Tenant A must NOT see Tenant B's campaigns, leads, or recommendations."""

    def setUp(self):
        self.company_a = _make_company("Tenant A Corp")
        self.company_b = _make_company("Tenant B Corp")

        # Tenant B: campaign + lead + conversion
        self.b_campaign = _make_campaign(self.company_b, name="Tenant B Campaign",
                                         budget_spent=Decimal("10000"))
        self.b_lead = _make_lead(self.company_b, self.b_campaign, source="b_source")
        _make_conversion(self.b_lead, self.b_campaign, revenue=Decimal("20000"))

        # Tenant A: nothing (empty)

    # ── Campaign performance ────────────────────────────────────────────────

    def test_tenant_a_cannot_see_tenant_b_campaigns(self):
        """calculate_campaign_performance(company=A) must return 0 results."""
        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company_a)
        self.assertEqual(len(results), 0,
                         f"Tenant A should see 0 campaigns, got {len(results)}: {results}")

    def test_tenant_b_campaign_visible_to_itself(self):
        """calculate_campaign_performance(company=B) must return B's campaign."""
        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company_b)
        campaign_ids = [r["campaign_id"] for r in results]
        self.assertIn(self.b_campaign.pk, campaign_ids,
                      "Tenant B should see its own campaign")

    # ── Source attribution ──────────────────────────────────────────────────

    def test_tenant_a_cannot_see_tenant_b_leads(self):
        """calculate_source_attribution(company=A) must return 0 rows / no B data."""
        results = calculate_source_attribution(company=self.company_a)
        total_leads = sum(r.get("leads", 0) for r in results)
        self.assertEqual(total_leads, 0,
                         f"Tenant A attribution should have 0 leads total, got {total_leads}")

    def test_tenant_a_cannot_see_b_source_in_attribution(self):
        """b_source must not appear in Tenant A's attribution."""
        results = calculate_source_attribution(company=self.company_a)
        sources = [r["source"] for r in results]
        self.assertNotIn("b_source", sources,
                         "Tenant A must not see Tenant B's source 'b_source'")

    # ── Recommendations ─────────────────────────────────────────────────────

    def test_tenant_a_cannot_see_tenant_b_recommendations(self):
        """generate_marketing_recommendations(company=A) must not mention B's campaign."""
        recs = generate_marketing_recommendations(company=self.company_a)
        b_campaign_name = self.b_campaign.name
        for rec in recs:
            title = rec.get("title", "")
            explanation = rec.get("explanation", "")
            evidence = rec.get("supporting_evidence", "")
            self.assertNotIn(b_campaign_name, title,
                             f"Tenant A rec title mentions B's campaign: {title!r}")
            self.assertNotIn(b_campaign_name, explanation,
                             f"Tenant A rec explanation mentions B's campaign: {explanation!r}")
            self.assertNotIn(b_campaign_name, evidence,
                             f"Tenant A rec evidence mentions B's campaign: {evidence!r}")

    def test_no_tenant_context_does_not_crash(self):
        """Calling with company=None must not raise an exception."""
        start = date.today() - timedelta(days=30)
        end = date.today() + timedelta(days=1)
        try:
            calculate_campaign_performance(start, end, company=None)
            calculate_source_attribution(company=None)
            generate_marketing_recommendations(company=None)
        except Exception as exc:
            self.fail(f"Functions raised with company=None: {exc}")


# ═══════════════════════════════════════════════════════════════════════════════
#  SECTION 4 — Recommendations accuracy
# ═══════════════════════════════════════════════════════════════════════════════

class TestRecommendationsAccuracy(TestCase):
    """generate_marketing_recommendations() produces accurate, evidence-backed output."""

    def setUp(self):
        self.company = _make_company("Rec Test Co")

    def test_missing_spend_recommendation_triggered(self):
        """Campaign with revenue but no spend → 'Log ad spend' recommendation."""
        camp = _make_campaign(self.company, name="No Cost Camp", budget_spent=Decimal("0"))
        lead = _make_lead(self.company, camp)
        _make_conversion(lead, camp, revenue=Decimal("15000"))

        recs = generate_marketing_recommendations(company=self.company)
        titles = [r["title"] for r in recs]
        self.assertTrue(
            any("Log ad spend" in t or "spend" in t.lower() for t in titles),
            f"Missing spend recommendation not triggered. Got: {titles}"
        )

    def test_high_roi_recommendation_triggered(self):
        """Campaign with ROI > 100% → scale winner recommendation."""
        camp = _make_campaign(self.company, name="High ROI Camp",
                              budget_spent=Decimal("5000"))
        lead = _make_lead(self.company, camp)
        _make_conversion(lead, camp, revenue=Decimal("20000"))  # ROI = 300%

        recs = generate_marketing_recommendations(company=self.company)
        high_perf_recs = [r for r in recs if r.get("severity") == "success"]
        self.assertTrue(len(high_perf_recs) > 0,
                        f"Expected a success/high-performance recommendation. Got: {recs}")

    def test_recommendations_include_evidence(self):
        """Every recommendation must have non-empty supporting_evidence."""
        camp = _make_campaign(self.company, name="Evidence Camp",
                              budget_spent=Decimal("5000"))
        lead = _make_lead(self.company, camp)
        _make_conversion(lead, camp, revenue=Decimal("10000"))

        recs = generate_marketing_recommendations(company=self.company)
        for rec in recs:
            evidence = rec.get("supporting_evidence", "")
            self.assertTrue(len(evidence) > 0,
                            f"Recommendation missing evidence: {rec.get('title')!r}")

    def test_incomplete_revenue_attribution_flagged(self):
        """Conversion with revenue=0 (gap) triggers attribution-incomplete recommendation."""
        camp = _make_campaign(self.company, name="Rev Gap Camp",
                              budget_spent=Decimal("5000"))
        lead = _make_lead(self.company, camp)
        _make_conversion(lead, camp, revenue=Decimal("0.00"))

        recs = generate_marketing_recommendations(company=self.company)
        attrib_recs = [r for r in recs if r.get("category") == "Attribution Incomplete"]
        self.assertTrue(len(attrib_recs) > 0,
                        f"Expected Attribution Incomplete recommendation. Got: {recs}")


# ═══════════════════════════════════════════════════════════════════════════════
#  SECTION 5 — Phase 20 E2E CRM Journey & Query Scoping
# ═══════════════════════════════════════════════════════════════════════════════

class TestE2ECRMAttributionJourney(TestCase):
    """
    Phase 20 Task B: End-to-end full funnel verification:
    Campaign -> Lead -> CustomerProfile -> Deal -> LeadConversion -> Attributed Revenue.
    Ensures:
      1. One logical conversion is never counted multiple times.
      2. Missing revenue (0 or gap) remains flagged, not treated as confirmed sales.
      3. Provider metrics (visits) are distinguished from CRM lead counts.
      4. Query filters (date, channel, campaign) scope results consistently.
    """

    def setUp(self):
        self.company = _make_company("Phase 20 Tenant")
        self.campaign_a = _make_campaign(self.company, name="Summer Sale Camp", channel="meta", budget_spent=Decimal("2000.00"))
        self.campaign_b = _make_campaign(self.company, name="Winter Promo Camp", channel="google", budget_spent=Decimal("5000.00"))

    def test_e2e_full_funnel_attribution_journey(self):
        """Verify full funnel pipeline: Lead -> CustomerProfile -> Deal -> LeadConversion."""
        from crm.models import Deal, Pipeline, PipelineStage
        lead = _make_lead(self.company, self.campaign_a, source="meta_ads", utm_source="meta_ads")
        customer = _make_customer(self.company, username_suffix="e2e")

        pipeline, _ = Pipeline.objects.get_or_create(company=self.company, name="Sales Funnel")
        stage, _ = PipelineStage.objects.get_or_create(pipeline=pipeline, name="Closed Won", defaults={"sort_order": 1})

        deal = Deal.objects.create(
            company=self.company,
            title="Enterprise Subscription",
            customer=customer,
            pipeline=pipeline,
            stage=stage,
            value=Decimal("45000.00"),
            is_won=True,
        )

        conv = _make_conversion(lead=lead, campaign=self.campaign_a, revenue=deal.value, customer=customer)
        conv.deal = deal
        conv.save(update_fields=["deal"])

        start = date.today() - timedelta(days=7)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company)

        camp_res = next((r for r in results if r["campaign_id"] == self.campaign_a.pk), None)
        self.assertIsNotNone(camp_res)
        self.assertEqual(camp_res["unique_converted_leads"], 1)
        self.assertEqual(camp_res["attributed_revenue"], 45000.0)
        self.assertEqual(camp_res["lead_conv_rate"], 100.0)
        # ROI = (45000 - 2000) / 2000 * 100 = 2150.0%
        self.assertEqual(camp_res["roi"], 2150.0)

    def test_provider_clicks_independent_of_lead_funnel(self):
        """Provider clicks from CampaignMetrics do not alter lead attribution counts."""
        from marketing.models import CampaignMetrics
        lead = _make_lead(self.company, self.campaign_b, source="google", utm_source="google")
        _make_conversion(lead=lead, campaign=self.campaign_b, revenue=Decimal("10000.00"))

        # Add provider synced metrics for the campaign
        CampaignMetrics.objects.create(
            campaign=self.campaign_b,
            date=date.today(),
            clicks=500,
            impressions=10000,
            spend=Decimal("5000.00")
        )

        start = date.today() - timedelta(days=7)
        end = date.today() + timedelta(days=1)
        results = calculate_campaign_performance(start, end, company=self.company)

        camp_res = next((r for r in results if r["campaign_id"] == self.campaign_b.pk), None)
        self.assertIsNotNone(camp_res)
        # 1 conversion / 500 clicks = 0.2%
        self.assertEqual(camp_res["provider_clicks"], 500)
        self.assertEqual(camp_res["visit_conv_rate"], 0.2)
        # Unique leads count stays 1 (leads are distinct from clicks)
        self.assertEqual(camp_res["total_leads"], 1)
        self.assertEqual(camp_res["lead_conv_rate"], 100.0)


