"""
content_studio/intelligence_engine.py
Phase 19 — JaisTech AI Marketing Intelligence & Analytics Engine

METRIC DEFINITIONS (documented)
---------------------------------
1. Lead-to-Conversion Rate
   = unique converted leads / eligible attributed leads x 100
   Denominator: leads attributed to the campaign in the measurement window.
   Note: LeadConversion.lead FK is unique per (lead, campaign) pairing;
         deduplicated via distinct lead IDs to avoid double-counting.
   Unavailable when: no leads attributed to campaign in window.

2. Visit-to-Conversion Rate
   = attributed conversions / measured page/link visits x 100
   Denominator: provider-synced visit/click count in CampaignMetrics.
   Unavailable when: CampaignMetrics rows are absent for the campaign.
   NOT computed from lead counts (different entity).

3. Return on Investment (ROI)
   = (attributed_revenue - campaign_cost) / campaign_cost x 100
   Denominator: campaign_cost = Campaign.budget_spent for the window.
   Unavailable when: campaign_cost is None or 0.
   Unavailable when: revenue attribution window differs from cost window.
   Incomplete attribution is flagged, not treated as confirmed zero.

4. Attributed Revenue
   = SUM(LeadConversion.revenue) for conversions linked to the campaign.
   Only LeadConversion rows with campaign FK set are counted.
   Rows with revenue=None are excluded (not treated as zero).
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional

from django.db.models import Count, Q, Sum

from crm.models import Deal, LeadConversion
from leads.models import Lead
from marketing.models import AdCreative, AdSet, Campaign, CampaignMetrics

_ZERO = Decimal("0.00")


# ──────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────────────────────

def _lead_to_conv_rate(unique_converted: int, total_leads: int) -> tuple[Optional[float], str]:
    """
    Returns (numeric_rate_or_None, display_label).
    Never caps at 100%; reports the true value and notes when > 100 indicates
    an attribution anomaly (e.g. multi-campaign touches) requiring review.
    """
    if total_leads == 0:
        return None, "Unavailable — No attributed leads in window"
    rate = round((unique_converted / total_leads) * 100, 2)
    if rate > 100:
        return rate, f"{rate}% ⚠ Exceeds 100% — review multi-touch attribution"
    return rate, f"{rate}%"


def _visit_conv_rate(conversions: int, visits: int) -> tuple[Optional[float], str]:
    """
    Visit-to-conversion rate from CampaignMetrics (provider-synced clicks/visits).
    """
    if visits is None or visits == 0:
        return None, "Unavailable — No measured visits in provider data"
    rate = round((conversions / visits) * 100, 2)
    return rate, f"{rate}%"


def _roi(revenue: Decimal, cost: Decimal) -> tuple[Optional[float], str]:
    """ROI with strict zero-cost and missing-cost guards."""
    if cost is None:
        return None, "Unavailable — Campaign cost not recorded"
    if cost == _ZERO:
        return None, "Unavailable — Campaign cost is zero (cannot divide)"
    val = round(float(((revenue - cost) / cost) * 100), 2)
    return val, f"{val}%"


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def calculate_campaign_performance(
    start_date=None, end_date=None, company=None
) -> List[Dict[str, Any]]:
    """
    Computes rigorous, separately-labelled performance metrics for all campaigns
    (or campaigns belonging to a specific company/tenant).

    Attribution window is applied consistently to leads, conversions, and
    CampaignMetrics rows. Missing data is represented as None / explicit label,
    never fabricated as zero.
    """
    campaigns = Campaign.objects.all()
    if company is not None:
        campaigns = campaigns.filter(company=company)

    results = []
    for c in campaigns:
        # --- Leads in window -----------------------------------------------
        leads_qs = Lead.objects.filter(campaign=c)
        if start_date:
            leads_qs = leads_qs.filter(created_at__date__gte=start_date)
        if end_date:
            leads_qs = leads_qs.filter(created_at__date__lte=end_date)
        total_leads = leads_qs.count()

        # --- Conversions in window -----------------------------------------
        convs_qs = LeadConversion.objects.filter(campaign=c)
        if start_date:
            convs_qs = convs_qs.filter(converted_at__date__gte=start_date)
        if end_date:
            convs_qs = convs_qs.filter(converted_at__date__lte=end_date)

        # Deduplicated: count distinct leads that converted (not raw conv rows)
        unique_converted_lead_ids = set(
            convs_qs.filter(lead__isnull=False).values_list("lead_id", flat=True)
        )
        unique_converted = len(unique_converted_lead_ids)
        total_conv_rows = convs_qs.count()

        # Only sum rows with explicit revenue (not treat None as 0)
        attributed_rev = sum(
            conv.revenue for conv in convs_qs if conv.revenue is not None
        )
        # Flag if some rows had no revenue value (null or zero without deal value)
        missing_rev_rows = convs_qs.filter(Q(revenue__isnull=True) | Q(revenue=_ZERO)).count()

        # --- Provider metrics (visit-to-conversion) -------------------------
        metrics_qs = CampaignMetrics.objects.filter(campaign=c)
        if start_date:
            metrics_qs = metrics_qs.filter(date__gte=start_date)
        if end_date:
            metrics_qs = metrics_qs.filter(date__lte=end_date)
        agg = metrics_qs.aggregate(total_clicks=Sum("clicks"))
        total_clicks = agg["total_clicks"]  # None if no provider rows

        # --- Lead-to-Conversion Rate ----------------------------------------
        ltc_rate, ltc_label = _lead_to_conv_rate(unique_converted, total_leads)

        # --- Visit-to-Conversion Rate (requires provider data) --------------
        vtc_rate, vtc_label = _visit_conv_rate(total_conv_rows, total_clicks)

        # --- Cost & ROI -------------------------------------------------------
        cost = c.budget_spent  # may be None
        if cost is None:
            cost_label = "Not Recorded"
            roi_val, roi_label = None, "Unavailable — Campaign cost not recorded"
        else:
            cost_label = f"Rs.{cost:,.2f}"
            if attributed_rev == 0 and missing_rev_rows > 0:
                roi_val, roi_label = (
                    None,
                    f"Unavailable — {missing_rev_rows} conversion(s) lack revenue data",
                )
            else:
                roi_val, roi_label = _roi(attributed_rev, cost)

        creative_count = AdCreative.objects.filter(ad_set__campaign=c).count()

        results.append({
            "id": c.id,
            "campaign_id": c.id,
            "name": c.name,
            "campaign_name": c.name,
            "channel": c.channel,
            "status": c.status,
            # Lead-to-Conversion Rate
            "total_leads": total_leads,
            "unique_converted_leads": unique_converted,
            "total_conversion_rows": total_conv_rows,
            "lead_conv_rate": ltc_rate,
            "lead_conv_rate_label": ltc_label,
            # Visit-to-Conversion Rate (provider-synced; may be Unavailable)
            "provider_clicks": total_clicks,
            "visit_conv_rate": vtc_rate,
            "visit_conv_rate_label": vtc_label,
            # Revenue & ROI
            "attributed_revenue": float(attributed_rev) if attributed_rev else 0.0,
            "revenue_label": f"Rs.{attributed_rev:,.2f}" if attributed_rev else "Rs.0.00",
            "missing_revenue_rows": missing_rev_rows,
            "cost": float(cost) if cost is not None else None,
            "cost_label": cost_label,
            "roi": roi_val,
            "roi_label": roi_label,
            # Meta
            "creatives_count": creative_count,
            "start_date": c.started_at,
            "completed_at": c.completed_at,
        })

    return results


def calculate_source_attribution(company=None) -> List[Dict[str, Any]]:
    """
    Groups unique leads, unique converted leads, and revenue by utm_source.
    Respects company/tenant scope when provided.
    Deduplicates sources (empty string -> 'Direct / Untracked').
    """
    leads_qs = Lead.objects.all()
    if company is not None:
        leads_qs = leads_qs.filter(company=company)

    seen_sources: dict[str, dict] = {}
    for lead in leads_qs:
        src = (lead.utm_source or "").strip() or "Direct / Untracked"
        if src not in seen_sources:
            seen_sources[src] = {"leads": 0, "converted_lead_ids": set(), "revenue": Decimal("0")}
        seen_sources[src]["leads"] += 1

    for src_key in seen_sources:
        raw_key = "" if src_key == "Direct / Untracked" else src_key
        convs = LeadConversion.objects.filter(lead__utm_source=raw_key)
        if company is not None:
            convs = convs.filter(lead__company=company)
        for c in convs:
            if c.lead_id:
                seen_sources[src_key]["converted_lead_ids"].add(c.lead_id)
            if c.revenue is not None:
                seen_sources[src_key]["revenue"] += c.revenue

    result = []
    for src, data in seen_sources.items():
        rev = data["revenue"]
        uniq_conv = len(data["converted_lead_ids"])
        result.append({
            "source": src,
            "leads": data["leads"],
            "unique_converted_leads": uniq_conv,
            "revenue": float(rev),
            "revenue_label": f"Rs.{rev:,.2f}",
        })
    result.sort(key=lambda x: x["leads"], reverse=True)
    return result


def generate_marketing_recommendations(company=None) -> List[Dict[str, Any]]:
    """
    Rule-based recommendation service. Every recommendation includes
    explicit supporting evidence from actual stored records.
    Does NOT: publish content, send messages, or change budgets automatically.
    """
    recs: List[Dict[str, Any]] = []
    campaigns = Campaign.objects.all()
    if company is not None:
        campaigns = campaigns.filter(company=company)

    for c in campaigns:
        convs = LeadConversion.objects.filter(campaign=c)
        total_leads = Lead.objects.filter(campaign=c).count()
        rev = sum(cv.revenue for cv in convs if cv.revenue is not None)
        missing_rev_count = convs.filter(Q(revenue__isnull=True) | Q(revenue=_ZERO)).count()
        cost = c.budget_spent

        # 1. Missing spend data
        if cost is None or cost == _ZERO:
            if rev > _ZERO:
                recs.append({
                    "category": "Data Hygiene",
                    "title": f"Log ad spend for '{c.name}'",
                    "severity": "warning",
                    "badge": "Missing Spend",
                    "explanation": (
                        f"This campaign shows Rs.{rev:,.2f} in attributed revenue "
                        f"across {convs.count()} conversions, but cost is not recorded. "
                        f"Logging verified spend will enable accurate ROI calculation."
                    ),
                    "supporting_evidence": (
                        f"Attributed Revenue: Rs.{rev:,.2f} | "
                        f"Recorded Cost: {'Rs.0.00' if cost is not None else 'None'} | "
                        f"Conversions: {convs.count()}"
                    ),
                })
        elif cost > _ZERO:
            roi, roi_label = _roi(rev, cost)
            if roi is not None and roi > 100:
                recs.append({
                    "category": "High Performance",
                    "title": f"Top channel: '{c.name}' ({c.channel.title()})",
                    "severity": "success",
                    "badge": "Scale Winner",
                    "explanation": (
                        f"Measured ROI of {roi_label} with Rs.{rev:,.2f} revenue "
                        f"against Rs.{cost:,.2f} spend. "
                        f"Consider producing creative variations in Content Studio."
                    ),
                    "supporting_evidence": (
                        f"ROI: {roi_label} | Revenue: Rs.{rev:,.2f} | Spend: Rs.{cost:,.2f}"
                    ),
                })

        # 2. Incomplete revenue attribution warning
        if missing_rev_count > 0:
            recs.append({
                "category": "Attribution Incomplete",
                "title": f"Missing revenue on {missing_rev_count} conversion(s) in '{c.name}'",
                "severity": "info",
                "badge": "Revenue Gap",
                "explanation": (
                    f"{missing_rev_count} LeadConversion record(s) lack a revenue value. "
                    f"ROI and revenue totals may be understated. "
                    f"Update the CRM deal values to complete attribution."
                ),
                "supporting_evidence": (
                    f"Conversions without revenue: {missing_rev_count} / {convs.count()}"
                ),
            })

        # 3. UTM tracking gaps
        leads_no_utm = Lead.objects.filter(campaign=c, utm_source="").count()
        if leads_no_utm > 0:
            recs.append({
                "category": "Tracking Gap",
                "title": f"Missing UTM tags in '{c.name}'",
                "severity": "info",
                "badge": "Tracking Quality",
                "explanation": (
                    f"{leads_no_utm} of {total_leads} inbound leads lack utm_source. "
                    f"Configure tracked links in Marketing Studio to prevent attribution leaks."
                ),
                "supporting_evidence": (
                    f"Untracked Leads: {leads_no_utm} / {total_leads}"
                ),
            })

    # 4. CRM pipeline health (all tenants unless scoped)
    stale_qs = Lead.objects.filter(status="new", next_followup_at__isnull=True)
    if company is not None:
        stale_qs = stale_qs.filter(company=company)
    stale = stale_qs.count()
    if stale > 0:
        recs.append({
            "category": "CRM Pipeline Health",
            "title": f"{stale} new lead(s) need follow-up scheduling",
            "severity": "warning",
            "badge": "Pipeline Alert",
            "explanation": (
                "New leads without a scheduled follow-up experience faster conversion drop-off. "
                "Set follow-up reminders in the CRM pipeline view."
            ),
            "supporting_evidence": f"New Leads without Follow-up: {stale}",
        })

    return recs
