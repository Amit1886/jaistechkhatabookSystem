"""
crm_webhooks/services.py — Phase 10: Full webhook processing pipeline
=======================================================================
Pipeline:
  External Platform → Webhook → Validation → Auth → Idempotency
  → Deduplication → Lead Normalization → Attribution → CRM
  → Assignment → Notification → Automation → Analytics

Safety:
  - Never auto-publishes
  - Never spends money
  - HMAC-SHA256 signature verification
  - Per-endpoint rate limiting (DB-based, Redis if available)
  - Full idempotency via idempotency_key
  - Exponential backoff retry (max 5 attempts)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
import traceback
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)


# ── Signature Verification ────────────────────────────────────────────────────

def verify_signature(payload_bytes: bytes, signature_header: str, secret: str) -> bool:
    """
    Verify HMAC-SHA256 signature.
    Supports formats:
      sha256=<hex>           (Facebook, GitHub style)
      v0=<hex>               (Slack style)
      <bare hex>             (plain hex)
    """
    if not signature_header or not secret:
        return False

    expected = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()

    # Strip prefix if present
    sig = signature_header
    for prefix in ("sha256=", "v0=", "sha1="):
        if sig.lower().startswith(prefix):
            sig = sig[len(prefix):]
            break

    return hmac.compare_digest(expected.lower(), sig.lower())


# ── API Key Authentication ────────────────────────────────────────────────────

def validate_api_key(request, endpoint) -> tuple[bool, str]:
    """
    Check Authorization: Bearer <api_key> header.
    Returns (is_valid, error_message).
    """
    if not endpoint.require_api_key:
        return True, ""

    auth_header = request.headers.get("Authorization") or request.META.get("HTTP_AUTHORIZATION", "")
    if not auth_header.startswith("Bearer "):
        # Also check X-API-Key header (Zapier / Make style)
        api_key = request.headers.get("X-Api-Key") or request.META.get("HTTP_X_API_KEY", "")
        if not api_key:
            return False, "Missing API key. Send 'Authorization: Bearer <api_key>' or 'X-Api-Key' header."
    else:
        api_key = auth_header[7:].strip()

    if api_key != endpoint.api_key:
        return False, "Invalid API key."
    return True, ""


# ── Rate Limiting ─────────────────────────────────────────────────────────────

def check_rate_limit(endpoint, ip_address: str = "") -> tuple[bool, str]:
    """
    Check rate limit per endpoint per minute.
    Uses Redis if available, otherwise DB count.
    Returns (allowed, error_message).
    """
    limit = endpoint.rate_limit_per_minute
    if limit <= 0:
        return True, ""

    window_start = timezone.now() - timedelta(minutes=1)

    # Try Redis first (faster)
    try:
        from django.core.cache import cache
        cache_key = f"wh_rl_{endpoint.pk}_{int(time.time() // 60)}"
        count = cache.get(cache_key, 0)
        if count >= limit:
            return False, f"Rate limit exceeded ({limit}/min). Try again in 1 minute."
        cache.set(cache_key, count + 1, timeout=65)
        return True, ""
    except Exception:
        pass

    # Fallback: DB count
    try:
        from crm_webhooks.models import WebhookDelivery
        count = WebhookDelivery.objects.filter(
            endpoint=endpoint,
            created_at__gte=window_start,
        ).count()
        if count >= limit:
            return False, f"Rate limit exceeded ({limit}/min). Try again in 1 minute."
    except Exception:
        pass

    return True, ""


# ── IP Allowlist ──────────────────────────────────────────────────────────────

def check_ip_allowlist(endpoint, ip_address: str) -> tuple[bool, str]:
    """Check if IP is in the endpoint's allowlist (empty = allow all)."""
    allowed = endpoint.allowed_ips
    if not allowed:
        return True, ""
    if ip_address in allowed:
        return True, ""
    return False, f"IP {ip_address} not in allowed list."


# ── Idempotency ───────────────────────────────────────────────────────────────

def check_idempotency(endpoint, idempotency_key: str):
    """
    Check if this event was already processed.
    Returns existing WebhookDelivery or None.
    """
    if not idempotency_key:
        return None
    from crm_webhooks.models import WebhookDelivery
    return WebhookDelivery.objects.filter(
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        status=WebhookDelivery.DeliveryStatus.SUCCESS,
    ).first()


# ── Payload Normalizer ────────────────────────────────────────────────────────

PLATFORM_NORMALIZERS = {
    "facebook": "_normalize_facebook",
    "instagram": "_normalize_facebook",   # same API format
    "google":    "_normalize_google",
    "linkedin":  "_normalize_linkedin",
    "zapier":    "_normalize_zapier",
    "make":      "_normalize_zapier",     # Make uses same key-value format
}


def normalize_payload(raw: dict, source: str, field_mapping: dict = None) -> dict:
    """Normalize platform-specific payload to standard lead fields."""
    fn_name = PLATFORM_NORMALIZERS.get(source, "_normalize_generic")
    fn = globals().get(fn_name, _normalize_generic)
    normalized = fn(raw)

    # Apply custom field mapping if configured on endpoint
    if field_mapping:
        for src_field, dst_field in field_mapping.items():
            if src_field in raw and dst_field not in normalized:
                normalized[dst_field] = raw[src_field]

    return normalized


def _normalize_facebook(raw: dict) -> dict:
    """Facebook / Meta Lead Ads format."""
    # Facebook sends leadgen_id + field_data list
    field_data = {}
    for entry in raw.get("entry", []):
        for change in entry.get("changes", []):
            val = change.get("value", {})
            for item in val.get("field_data", []):
                field_data[item.get("name", "").lower()] = (item.get("values") or [""])[0]

    if not field_data:
        # Simple flat format
        field_data = {k.lower(): v for k, v in raw.items()}

    return {
        "name":         field_data.get("full_name") or field_data.get("name", ""),
        "email":        field_data.get("email", ""),
        "mobile":       field_data.get("phone_number") or field_data.get("mobile", ""),
        "city":         field_data.get("city", ""),
        "company_name": field_data.get("company_name", ""),
        "external_id":  raw.get("leadgen_id", "") or field_data.get("id", ""),
        "source":       "facebook",
        "source_platform": "meta_lead_ads",
        "metadata":     {"raw": raw},
    }


def _normalize_google(raw: dict) -> dict:
    """Google Ads / Lead Form format."""
    user_col = raw.get("userColumnData", [])
    field_map = {item.get("columnId", ""): item.get("stringValue", "") for item in user_col}
    return {
        "name":         field_map.get("FULL_NAME", ""),
        "email":        field_map.get("EMAIL", ""),
        "mobile":       field_map.get("PHONE_NUMBER", ""),
        "city":         field_map.get("CITY", ""),
        "external_id":  raw.get("leadId", ""),
        "source":       "google_lead_form",
        "source_platform": "google_ads",
        "utm_campaign": raw.get("campaignName", ""),
        "metadata":     {"raw": raw},
    }


def _normalize_linkedin(raw: dict) -> dict:
    """LinkedIn Lead Gen Form format."""
    fields = {f.get("questionType", "").lower(): f.get("answer", "") for f in raw.get("leadFormResponse", {}).get("answers", [])}
    return {
        "name":         f"{fields.get('firstname', '')} {fields.get('lastname', '')}".strip(),
        "email":        fields.get("emailaddress", ""),
        "mobile":       fields.get("phone", ""),
        "company_name": fields.get("companyname", ""),
        "external_id":  str(raw.get("leadId", "")),
        "source":       "linkedin",
        "source_platform": "linkedin_lead_forms",
        "metadata":     {"raw": raw},
    }


def _normalize_zapier(raw: dict) -> dict:
    """Zapier / Make generic key-value format."""
    return {
        "name":         raw.get("name") or raw.get("full_name", ""),
        "email":        raw.get("email", ""),
        "mobile":       raw.get("mobile") or raw.get("phone", ""),
        "city":         raw.get("city", ""),
        "state":        raw.get("state", ""),
        "company_name": raw.get("company") or raw.get("company_name", ""),
        "source":       raw.get("source", "webhook"),
        "utm_source":   raw.get("utm_source", ""),
        "utm_medium":   raw.get("utm_medium", ""),
        "utm_campaign": raw.get("utm_campaign", ""),
        "metadata":     {"raw": raw},
    }


def _normalize_generic(raw: dict) -> dict:
    """Generic passthrough normalizer."""
    return {
        "name":         raw.get("name") or raw.get("full_name", ""),
        "email":        raw.get("email", ""),
        "mobile":       raw.get("mobile") or raw.get("phone") or raw.get("whatsapp", ""),
        "city":         raw.get("city", ""),
        "state":        raw.get("state", ""),
        "country":      raw.get("country", ""),
        "company_name": raw.get("company") or raw.get("company_name") or raw.get("business", ""),
        "external_id":  str(raw.get("id") or raw.get("lead_id") or raw.get("external_id", "")),
        "source":       raw.get("source", "webhook"),
        "utm_source":   raw.get("utm_source", ""),
        "utm_medium":   raw.get("utm_medium", ""),
        "utm_campaign": raw.get("utm_campaign", ""),
        "utm_term":     raw.get("utm_term", ""),
        "utm_content":  raw.get("utm_content", ""),
        "metadata":     {"raw": raw},
    }


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def process_webhook(endpoint, raw_payload: dict, headers: dict = None,
                    ip_address: str = "", signature: str = "") -> dict:
    """
    Full enterprise webhook processing pipeline.
    Returns: { delivery, lead, created, status, error }
    """
    from crm_webhooks.models import WebhookDelivery, WebhookDeliveryError

    headers = headers or {}
    log_steps = []

    def log(step, detail=""):
        log_steps.append({"step": step, "detail": detail, "at": timezone.now().isoformat()})
        logger.debug("[Webhook] %s: %s", step, detail)

    # 1. Signature verification
    log("signature_check")
    if endpoint.require_signature:
        payload_bytes = json.dumps(raw_payload, separators=(",", ":")).encode()
        if not verify_signature(payload_bytes, signature, endpoint.hmac_secret):
            log("signature_failed", "Invalid HMAC signature")
            return {"delivery": None, "lead": None, "created": False,
                    "status": "auth_failed", "error": "Invalid signature"}
    log("signature_ok")

    # 2. Idempotency check
    idempotency_key = (
        str(raw_payload.get("leadgen_id") or raw_payload.get("leadId") or
            raw_payload.get("id") or raw_payload.get("event_id") or "")
    )
    log("idempotency_check", idempotency_key)
    existing = check_idempotency(endpoint, idempotency_key)
    if existing:
        log("idempotency_skip", f"Already processed: Delivery#{existing.pk}")
        from crm_webhooks.models import WebhookDelivery
        # Create a skipped delivery record
        skipped = WebhookDelivery.objects.create(
            endpoint=endpoint,
            raw_payload=raw_payload,
            headers=headers,
            ip_address=ip_address,
            signature=signature,
            idempotency_key=idempotency_key,
            status=WebhookDelivery.DeliveryStatus.SKIPPED,
            processing_log=log_steps,
        )
        return {"delivery": skipped, "lead": existing.lead, "created": False,
                "status": "skipped", "error": ""}

    # Create delivery record
    from crm_webhooks.models import WebhookDelivery
    delivery = WebhookDelivery.objects.create(
        endpoint=endpoint,
        raw_payload=raw_payload,
        headers=headers,
        ip_address=ip_address,
        signature=signature,
        idempotency_key=idempotency_key,
        status=WebhookDelivery.DeliveryStatus.PROCESSING,
        processing_log=log_steps,
    )

    try:
        # 3. Normalize payload
        source = endpoint.default_source_tag or endpoint.source
        log("normalize", f"source={source}")
        normalized = normalize_payload(raw_payload, source, endpoint.field_mapping)
        normalized["source"] = source
        if endpoint.campaign_id:
            normalized["campaign_id"] = endpoint.campaign_id
        delivery.normalized_payload = normalized
        log("normalize_done", f"name={normalized.get('name')}, mobile={normalized.get('mobile')}")

        # 4. Lead ingestion (includes deduplication internally)
        log("ingest_lead")
        from leads.services import ingest_lead
        lead, created = ingest_lead(
            company=endpoint.company,
            payload=normalized,
            source=source,
        )
        log("ingest_done", f"lead_id={lead.pk}, created={created}")

        # 5. Update delivery record
        delivery.lead         = lead
        delivery.lead_created = created
        delivery.status       = WebhookDelivery.DeliveryStatus.SUCCESS
        delivery.attempts     = 1
        delivery.last_attempt_at = timezone.now()
        delivery.processing_log  = log_steps
        delivery.save()

        # 6. Update endpoint stats
        WebhookEndpoint = endpoint.__class__
        update_kwargs = {
            "total_deliveries": endpoint.total_deliveries + 1,
            "last_delivery_at": timezone.now(),
        }
        if created:
            update_kwargs["total_leads"] = endpoint.total_leads + 1
        else:
            update_kwargs["total_duplicates"] = endpoint.total_duplicates + 1
        WebhookEndpoint.objects.filter(pk=endpoint.pk).update(**update_kwargs)

        return {"delivery": delivery, "lead": lead, "created": created,
                "status": "success", "error": ""}

    except Exception as exc:
        tb = traceback.format_exc()
        log("error", str(exc))
        logger.exception("Webhook processing failed: %s", exc)

        delivery.status          = WebhookDelivery.DeliveryStatus.FAILED
        delivery.attempts        = 1
        delivery.last_attempt_at = timezone.now()
        delivery.processing_log  = log_steps

        # Schedule retry if attempts < max
        if delivery.attempts < delivery.max_attempts:
            delivery.status = WebhookDelivery.DeliveryStatus.RETRYING
            delay_seconds = 60 * (2 ** delivery.attempts)  # exponential backoff
            delivery.next_retry_at = timezone.now() + timedelta(seconds=delay_seconds)
        delivery.save()

        WebhookDeliveryError.objects.create(
            delivery=delivery,
            attempt=delivery.attempts,
            error_type=type(exc).__name__,
            error_message=str(exc),
            traceback=tb,
        )
        endpoint.__class__.objects.filter(pk=endpoint.pk).update(
            total_errors=endpoint.total_errors + 1,
        )
        return {"delivery": delivery, "lead": None, "created": False,
                "status": "error", "error": str(exc)}


def replay_delivery(delivery, actor=None) -> dict:
    """Manually replay a failed or errored webhook delivery."""
    from crm_webhooks.models import WebhookReplay

    result = process_webhook(
        endpoint=delivery.endpoint,
        raw_payload=delivery.raw_payload,
        headers=delivery.headers,
        ip_address=delivery.ip_address or "",
        signature=delivery.signature or "",
    )

    WebhookReplay.objects.create(
        delivery=delivery,
        requested_by=actor,
        result_status=result.get("status", ""),
        result_detail=result.get("error", ""),
    )
    return result
