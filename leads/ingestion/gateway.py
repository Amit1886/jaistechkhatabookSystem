"""
leads/ingestion/gateway.py
───────────────────────────
LeadIngestionGateway — the ONE entry point for ALL 23 lead sources.

Usage:
    from leads.ingestion.gateway import LeadIngestionGateway

    lead, is_new = LeadIngestionGateway.ingest(
        source="facebook",
        raw_payload=payload,
        company=company,
        actor=request.user,   # optional
    )

Every caller — Facebook webhook, WhatsApp handler, chatbot, form POST,
CSV import, etc. — calls this single method. The gateway:
  1. Selects the right adapter to normalise the source payload.
  2. Calls `ingest_lead()` which does Phase 3 dedup internally.
  3. Returns (lead, is_new).
"""
from __future__ import annotations

from typing import Optional, Tuple

from leads.ingestion.adapters import (
    normalize_ai_agent,
    normalize_chatbot,
    normalize_csv_row,
    normalize_facebook,
    normalize_form,
    normalize_generic,
    normalize_google,
    normalize_instagram_dm,
    normalize_linkedin,
    normalize_messenger,
    normalize_registration,
    normalize_whatsapp,
    normalize_youtube,
)


# Map source string → adapter function
_ADAPTER_MAP = {
    "facebook":        normalize_facebook,
    "instagram":       normalize_facebook,      # Instagram Lead Ads use FB format
    "google":          normalize_google,
    "google_lead_form": normalize_google,
    "whatsapp":        normalize_whatsapp,
    "whatsapp_click":  normalize_whatsapp,
    "instagram_dm":    normalize_instagram_dm,
    "messenger":       normalize_messenger,
    "linkedin":        normalize_linkedin,
    "youtube":         normalize_youtube,
    "chatbot":         normalize_chatbot,
    "ai_agent":        normalize_ai_agent,
    "contact_form":    lambda p: normalize_form(p, source="contact_form"),
    "landing_page":    lambda p: normalize_form(p, source="landing_page"),
    "website":         lambda p: normalize_form(p, source="website"),
    "registration":    normalize_registration,
    "csv_import":      normalize_csv_row,
}

_GENERIC_SOURCES = {
    "manual", "api", "webhook", "referral", "qr", "phone", "sms", "email",
}


class LeadIngestionGateway:
    """
    Single, unified lead ingestion entry point.

    All 23 sources funnel through this class.
    """

    @classmethod
    def ingest(
        cls,
        *,
        source: str,
        raw_payload: dict,
        company,
        actor=None,
    ) -> Tuple[object, bool]:
        """
        Normalise + ingest a lead from any source.

        Returns:
            (lead, is_new) — lead is the Lead instance,
                             is_new=True if created, False if duplicate merged.
        """
        from leads.services import ingest_lead

        source = (source or "webhook").lower().strip()
        payload = cls._normalise(source=source, raw_payload=raw_payload or {})

        # Ensure source field is always set (adapter may override)
        payload.setdefault("source", source)

        lead, is_new = ingest_lead(
            company=company,
            payload=payload,
            source=source,
            actor=actor,
        )
        return lead, is_new

    @classmethod
    def ingest_csv(
        cls,
        *,
        rows: list,
        company,
        actor=None,
    ) -> dict:
        """
        Bulk ingest from a list of CSV row dicts.

        Returns:
            {"created": N, "merged": N, "errors": N}
        """
        results = {"created": 0, "merged": 0, "errors": 0}
        for row in rows:
            try:
                _, is_new = cls.ingest(
                    source="csv_import",
                    raw_payload=row,
                    company=company,
                    actor=actor,
                )
                if is_new:
                    results["created"] += 1
                else:
                    results["merged"] += 1
            except Exception:
                results["errors"] += 1
        return results

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------
    @classmethod
    def _normalise(cls, *, source: str, raw_payload: dict) -> dict:
        """Select adapter and normalise raw_payload."""
        if source in _GENERIC_SOURCES:
            return normalize_generic(source, raw_payload)
        adapter = _ADAPTER_MAP.get(source)
        if adapter:
            return adapter(raw_payload)
        # Unknown source → generic passthrough
        return normalize_generic(source, raw_payload)
