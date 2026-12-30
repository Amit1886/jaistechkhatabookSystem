from __future__ import annotations

from django.db import models, transaction
from django.db.models import Count

from leads.models import Lead, LeadActivity


def _company_from_user(user):
    return getattr(getattr(user, "userprofile", None), "company", None)


@transaction.atomic
def assign_lead(lead: Lead, *, assigned_to, actor=None, reason: str = "") -> Lead:
    lead.assigned_to = assigned_to
    lead.save(update_fields=["assigned_to", "updated_at"])
    LeadActivity.objects.create(
        lead=lead,
        actor=actor,
        activity_type="assign",
        note=(reason or "")[:500],
        payload={"assigned_to": getattr(assigned_to, "id", None)},
    )
    return lead


def auto_assign_lead(*, lead: Lead, fallback_user=None):
    """
    Best-effort lead assignment:
    - Prefer agents matching the lead's pincode (via userprofile.pincode)
    - Otherwise leave unassigned or use fallback_user if provided.
    """
    if lead.assigned_to_id:
        return lead

    from django.contrib.auth import get_user_model

    User = get_user_model()
    company = lead.company

    if lead.pincode_id:
        candidates = (
            User.objects.filter(role__in=["agent", "super_agent"], userprofile__pincode_id=lead.pincode_id)
            .distinct()
            .only("id")
        )
        candidate_ids = list(candidates.values_list("id", flat=True))
        if candidate_ids:
            loads = (
                Lead.objects.filter(company=company, assigned_to_id__in=candidate_ids)
                .exclude(status__in=["won", "lost"])
                .values("assigned_to_id")
                .annotate(c=Count("id"))
            )
            load_map = {r["assigned_to_id"]: r["c"] for r in loads}
            chosen = min(candidate_ids, key=lambda uid: load_map.get(uid, 0))
            lead.assigned_to_id = chosen
            lead.save(update_fields=["assigned_to", "updated_at"])
            return lead

    if fallback_user:
        lead.assigned_to = fallback_user
        lead.save(update_fields=["assigned_to", "updated_at"])
    return lead


@transaction.atomic
def promote_lead_to_crm(lead: Lead):
    """
    Promotes a Lead into the CRM system:
    1. Finds or creates a CustomerProfile linked to the lead.
    2. Creates a Deal in the company's default Pipeline (if one exists).
    3. Links lead.crm_customer back to the CustomerProfile.

    Safe to call multiple times — idempotent by design.
    Returns the CustomerProfile (or None if not possible).
    """
    from django.contrib.auth import get_user_model
    from crm.models import CustomerProfile, Deal, Pipeline, PipelineStage

    User = get_user_model()
    company = lead.company

    # Already promoted — skip
    if lead.crm_customer_id:
        return lead.crm_customer

    user = None
    if lead.mobile:
        user = User.objects.filter(mobile=lead.mobile).first()
    if user is None and lead.email:
        user = User.objects.filter(email=lead.email).first()

    crm_customer = None

    if user:
        crm_customer, created = CustomerProfile.objects.get_or_create(
            user=user,
            defaults={
                "company": company,
                "lifecycle_stage": "lead",
                "metadata": {
                    "lead_id": lead.pk,
                    "lead_source": lead.source,
                    "campaign_id": lead.campaign_id,
                },
            },
        )
        if not created:
            if crm_customer.lifecycle_stage in ("", "lead"):
                crm_customer.lifecycle_stage = "lead"
                crm_customer.metadata.update({
                    "lead_id": lead.pk,
                    "lead_source": lead.source,
                    "campaign_id": lead.campaign_id,
                })
                crm_customer.save(update_fields=["lifecycle_stage", "metadata"])
    else:
        # If no user account matches by phone/email, automatically provision a customer User
        # so lead promotion never fails or gets dropped.
        username_candidate = (
            f"lead_{lead.mobile}" if lead.mobile
            else f"lead_{lead.pk}_{timezone.now().strftime('%s')}"
        )
        base_username = username_candidate[:30]
        final_username = base_username
        counter = 1
        while User.objects.filter(username=final_username).exists():
            final_username = f"{base_username[:25]}_{counter}"
            counter += 1

        name_parts = (lead.name or "Customer").strip().split(maxsplit=1)
        first_name = name_parts[0] if name_parts else "Lead"
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        user = User.objects.create_user(
            username=final_username,
            email=lead.email or "",
            first_name=first_name,
            last_name=last_name,
        )
        if hasattr(user, "mobile") and lead.mobile:
            user.mobile = lead.mobile
            user.save(update_fields=["mobile"])

        crm_customer, created = CustomerProfile.objects.get_or_create(
            user=user,
            defaults={
                "company": company,
                "lifecycle_stage": "lead",
                "metadata": {
                    "lead_id": lead.pk,
                    "lead_source": lead.source,
                    "campaign_id": lead.campaign_id,
                },
            },
        )

    # Link back + mark conversion
    lead.crm_customer = crm_customer
    lead.conversion_status = Lead.ConversionStatus.CONVERTED
    lead.status = Lead.Status.WON
    lead.save(update_fields=["crm_customer", "conversion_status", "status", "updated_at"])

    # Auto-create a Deal in the default pipeline (best-effort)
    try:
        default_pipeline = Pipeline.objects.filter(
            company=company, is_active=True, is_default=True
        ).first()
        if default_pipeline is None:
            default_pipeline = Pipeline.objects.filter(
                company=company, is_active=True
            ).first()

        if default_pipeline:
            first_stage = PipelineStage.objects.filter(
                pipeline=default_pipeline, is_active=True
            ).order_by("sort_order").first()

            deal = Deal.objects.filter(
                customer=crm_customer, pipeline=default_pipeline
            ).first()
            if first_stage and deal is None:
                deal = Deal.objects.create(
                    company=company,
                    pipeline=default_pipeline,
                    stage=first_stage,
                    customer=crm_customer,
                    title=f"Lead: {lead.name or lead.mobile or lead.email or 'Unknown'}",
                    description=f"Auto-created from lead #{lead.pk} (source: {lead.source})",
                    metadata={
                        "lead_id": lead.pk,
                        "campaign_id": lead.campaign_id,
                        "auto_created": True,
                    },
                )
            if deal:
                from crm.models import LeadConversion
                LeadConversion.objects.get_or_create(
                    lead=lead,
                    customer=crm_customer,
                    defaults={
                        "deal": deal,
                        "campaign": lead.campaign,
                        "revenue": deal.value or 0,
                        "roi_data": {
                            "lead_source": lead.source,
                            "campaign_id": lead.campaign_id,
                            "deal_id": deal.pk,
                        },
                    },
                )
    except Exception:
        pass  # Never break the lead save flow

    return crm_customer


# ---------------------------------------------------------------------------
# Phase 2 + 3 Upgraded: ingest_lead()
# ---------------------------------------------------------------------------
def ingest_lead(
    *,
    company,
    payload: dict,
    source: str = "webhook",
    actor=None,
):
    """
    Unified lead ingestion with Phase 3 Zero Duplicate Engine.

    Flow:
    1. Normalise and validate the incoming payload.
    2. Call duplicate_engine.find_duplicate() with per-company rules.
    3a. DUPLICATE found -> merge_duplicate() -> return (existing_lead, False)
    3b. NEW lead -> create Lead + LeadActivity -> auto-assign -> notify.

    All 23 sources call this via LeadIngestionGateway.
    """
    from django.utils import timezone
    from leads.duplicate_engine import find_duplicate, merge_duplicate

    payload = payload or {}
    source = (payload.get("source") or source or Lead.Source.WEBHOOK).lower()
    valid_sources = {choice for choice, _ in Lead.Source.choices}
    if source not in valid_sources:
        source = Lead.Source.WEBHOOK

    def value(key, limit=None):
        result = str(payload.get(key) or "").strip()
        return result[:limit] if limit else result

    external_id     = value("external_id", 160) or value("lead_id", 160)
    mobile          = value("mobile", 20) or value("phone", 20) or value("whatsapp", 20)
    whatsapp_number = value("whatsapp_number", 20) or value("wa_id", 20)
    email           = value("email", 254).lower()

    # Resolve campaign FK
    campaign = None
    campaign_id = payload.get("campaign_id")
    if campaign_id:
        from marketing.models import Campaign
        campaign = Campaign.objects.filter(pk=campaign_id, company=company).first()

    # Validate lead_stage
    valid_stages = {choice for choice, _ in Lead.LeadStage.choices}
    raw_stage = value("lead_stage", 20)
    lead_stage = raw_stage if raw_stage in valid_stages else Lead.LeadStage.AWARENESS

    # Full attrs dict — all Phase 2 fields
    attrs = {
        "name":             value("name", 160) or value("full_name", 160),
        "mobile":           mobile,
        "whatsapp_number":  whatsapp_number,
        "email":            email,
        "company_name":     value("company_name", 180) or value("company", 180),
        "city":             value("city", 100),
        "state":            value("state", 100),
        "country":          value("country", 100),
        "source":           source,
        "source_platform":  value("source_platform", 60) or source,
        "lead_stage":       lead_stage,
        "assigned_team":    value("assigned_team", 100),
        "campaign":         campaign,
        "ad_set":           value("ad_set", 160),
        "ad":               value("ad", 160),
        "keyword":          value("keyword", 160),
        "landing_page":     value("landing_page", 200),
        "utm_source":       value("utm_source", 160),
        "utm_medium":       value("utm_medium", 160),
        "utm_campaign":     value("utm_campaign", 160),
        "utm_term":         value("utm_term", 160),
        "utm_content":      value("utm_content", 160),
        "external_id":      external_id,
        "consent":          bool(payload.get("consent", False)),
        "communication_preferences": payload.get("communication_preferences") or {},
        "tags":             payload.get("tags") if isinstance(payload.get("tags"), list) else [],
        "pincode_text":     value("pincode_text", 12) or value("pincode", 12),
    }

    touch = {
        "source":       source,
        "at":           timezone.now().isoformat(),
        "campaign_id":  getattr(campaign, "pk", None),
        "utm_source":   attrs["utm_source"],
        "utm_medium":   attrs["utm_medium"],
        "utm_campaign": attrs["utm_campaign"],
    }

    with transaction.atomic():
        # Phase 3: Smart duplicate check
        result = find_duplicate(
            company=company,
            mobile=mobile,
            email=email,
            whatsapp_number=whatsapp_number,
            external_id=external_id,
        )

        if result.found:
            payload["_dedup_confidence"] = result.confidence
            payload["_dedup_match_type"] = result.match_type
            merge_duplicate(
                existing_lead=result.lead,
                new_payload=attrs,
                touch_data=touch,
                campaign=campaign,
            )
            return result.lead, False

        # New lead
        lead = Lead.objects.create(
            company=company,
            created_by=actor,
            interaction_count=1,
            conversion_status=Lead.ConversionStatus.PENDING,
            first_touch=touch,
            last_touch=touch,
            metadata={
                "attribution_history": [touch],
                "raw_fields": payload.get("custom_fields") or {},
            },
            **attrs,
        )
        LeadActivity.objects.create(
            lead=lead,
            actor=actor,
            activity_type="created",
            note="Lead received through ingestion gateway",
            payload=touch,
        )

    # Post-creation (outside atomic block)
    auto_assign_lead(lead=lead)
    try:
        from crm_workflow.services import notify_sales_team
        notify_sales_team(lead)
    except Exception:
        pass
    return lead, True