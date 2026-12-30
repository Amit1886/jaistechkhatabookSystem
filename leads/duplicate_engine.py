"""
leads/duplicate_engine.py
─────────────────────────
Phase 3 — Zero Duplicate Lead Engine

Central entry point: find_duplicate() + merge_duplicate()

Every inbound lead must pass through find_duplicate() BEFORE creation.
If a match is found, merge_duplicate() is called instead of creating a new Lead.

Design:
  - Configurable per company via LeadDuplicateRule model.
  - If no rule exists, falls back to safe defaults (check mobile + email + whatsapp).
  - Returns a DuplicateCheckResult so the caller decides what to do.
  - All DB writes happen inside the caller's transaction.atomic() block.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from django.db.models import Q
from django.utils import timezone


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------
@dataclass
class DuplicateCheckResult:
    found:      bool                    # True if a duplicate was found
    lead:       Optional[object] = None # The existing Lead instance (or None)
    match_type: str             = ""    # e.g. "mobile", "email", "whatsapp", "external_id"
    confidence: int             = 0     # 0-100 confidence score

    @property
    def is_duplicate(self) -> bool:
        return self.found


# ---------------------------------------------------------------------------
# Default rules (used when no LeadDuplicateRule exists for company)
# ---------------------------------------------------------------------------
_DEFAULTS = {
    "is_active":            True,
    "check_mobile":         True,
    "check_email":          True,
    "check_whatsapp":       True,
    "check_external_id":    True,
    "check_crm_customer":   True,
    "check_open_lead_only": False,
    "dedup_window_days":    0,
    "auto_merge":           True,
}


def _get_rule(company) -> dict:
    """Return dedup config dict — from DB rule or defaults."""
    if company is None:
        return _DEFAULTS.copy()
    try:
        from leads.models import LeadDuplicateRule
        rule = LeadDuplicateRule.objects.filter(company=company, is_active=True).first()
        if rule:
            return {
                "is_active":            rule.is_active,
                "check_mobile":         rule.check_mobile,
                "check_email":          rule.check_email,
                "check_whatsapp":       rule.check_whatsapp,
                "check_external_id":    rule.check_external_id,
                "check_crm_customer":   rule.check_crm_customer,
                "check_open_lead_only": rule.check_open_lead_only,
                "dedup_window_days":    rule.dedup_window_days,
                "auto_merge":           rule.auto_merge,
            }
    except Exception:
        pass
    return _DEFAULTS.copy()


# ---------------------------------------------------------------------------
# Core: find_duplicate()
# ---------------------------------------------------------------------------
def find_duplicate(
    *,
    company,
    mobile: str = "",
    email: str = "",
    whatsapp_number: str = "",
    external_id: str = "",
) -> DuplicateCheckResult:
    """
    Check whether an incoming lead matches an existing record.

    Steps:
    1. Load per-company LeadDuplicateRule (or use defaults).
    2. Build OR query from enabled check fields.
    3. Apply scope filters (open-only, time window).
    4. Pick best match (highest interaction_count then most recent).
    5. Return DuplicateCheckResult.
    """
    from leads.models import Lead

    rule = _get_rule(company)
    if not rule["is_active"]:
        return DuplicateCheckResult(found=False)

    lookup = Q()

    if rule["check_external_id"] and external_id:
        lookup |= Q(external_id=external_id)

    if rule["check_mobile"] and mobile:
        lookup |= Q(mobile=mobile)

    if rule["check_whatsapp"] and whatsapp_number:
        lookup |= Q(whatsapp_number=whatsapp_number)
        lookup |= Q(mobile=whatsapp_number)  # WA number may equal mobile

    if rule["check_email"] and email:
        lookup |= Q(email__iexact=email)

    if not lookup:
        return DuplicateCheckResult(found=False)

    # --- Base queryset ---
    qs = Lead.objects.select_for_update().filter(company=company).filter(lookup)

    # --- Scope: open leads only ---
    if rule["check_open_lead_only"]:
        qs = qs.exclude(status__in=["won", "lost"])

    # --- Scope: time window ---
    window = int(rule.get("dedup_window_days") or 0)
    if window > 0:
        cutoff = timezone.now() - timezone.timedelta(days=window)
        qs = qs.filter(created_at__gte=cutoff)

    # --- Pick best match (most interactions first = richest record) ---
    existing = qs.order_by("-interaction_count", "-created_at").first()

    if existing is None:
        return DuplicateCheckResult(found=False)

    # Determine primary match type and confidence
    match_type, confidence = "unknown", 70
    if external_id and getattr(existing, "external_id", "") == external_id:
        match_type, confidence = "external_id", 100
    elif mobile and getattr(existing, "mobile", "") == mobile:
        match_type, confidence = "mobile", 90
    elif whatsapp_number and (
        getattr(existing, "whatsapp_number", "") == whatsapp_number
        or getattr(existing, "mobile", "") == whatsapp_number
    ):
        match_type, confidence = "whatsapp", 85
    elif email and (getattr(existing, "email", "") or "").lower() == email.lower():
        match_type, confidence = "email", 80

    return DuplicateCheckResult(
        found=True,
        lead=existing,
        match_type=match_type,
        confidence=confidence,
    )


# ---------------------------------------------------------------------------
# Core: merge_duplicate()
# ---------------------------------------------------------------------------
def merge_duplicate(
    existing_lead,
    new_payload: dict,
    touch_data: dict,
    campaign=None,
) -> None:
    """
    Merge an incoming lead's data into an existing lead.

    Rules:
    - Only ENRICH — never overwrite an existing non-empty value.
    - Always append to attribution history (capped at 100 entries).
    - Always increment interaction_count.
    - Always update last_touch + last_contacted_at.
    - Always log a LeadActivity(type="duplicate_merged").
    - Never raise — errors are swallowed to protect the inbound flow.
    """
    from leads.models import LeadActivity

    try:
        ENRICHABLE_FIELDS = [
            "name", "mobile", "whatsapp_number", "email", "company_name",
            "city", "state", "country", "source_platform",
            "ad_set", "ad", "keyword", "landing_page",
            "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
            "pincode_text", "assigned_team",
        ]

        changed: list = []

        for field_name in ENRICHABLE_FIELDS:
            new_val = new_payload.get(field_name, "")
            if not new_val:
                continue
            existing_val = getattr(existing_lead, field_name, "") or ""
            if not existing_val:
                setattr(existing_lead, field_name, new_val)
                changed.append(field_name)

        # Campaign: fill in if missing
        if campaign and not existing_lead.campaign_id:
            existing_lead.campaign = campaign
            changed.append("campaign")

        # Tags: union-merge (no duplicates)
        new_tags = new_payload.get("tags") or []
        if new_tags:
            existing_tags = set(existing_lead.tags or [])
            existing_tags.update(new_tags)
            existing_lead.tags = list(existing_tags)
            if "tags" not in changed:
                changed.append("tags")

        # Attribution history
        metadata = existing_lead.metadata or {}
        history = metadata.setdefault("attribution_history", [])
        history.append(touch_data)
        metadata["attribution_history"] = history[-100:]
        existing_lead.metadata = metadata
        existing_lead.last_touch = touch_data
        existing_lead.interaction_count = (existing_lead.interaction_count or 0) + 1
        existing_lead.last_contacted_at = timezone.now()

        update_fields = [
            *changed,
            "metadata", "last_touch", "interaction_count",
            "last_contacted_at", "updated_at",
        ]
        existing_lead.save(update_fields=update_fields)

        # Log activity
        LeadActivity.objects.create(
            lead=existing_lead,
            activity_type="duplicate_merged",
            note="Duplicate lead merged — attribution enriched from new inbound",
            payload={
                **touch_data,
                "confidence": new_payload.get("_dedup_confidence", 0),
                "match_type": new_payload.get("_dedup_match_type", ""),
                "enriched_fields": changed,
            },
        )

    except Exception:
        pass  # Never break the inbound flow
