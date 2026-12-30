import os
import re
import requests
from django.conf import settings
from django.core.cache import cache


def _normalize_phone(phone: str) -> str | None:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 10 or len(digits) > 15:
        return None
    return digits


def send_pdf_document_via_whatsapp(
    phone: str,
    pdf_bytes: bytes,
    filename: str,
    caption: str = "",
    idempotency_key: str | None = None,
    max_retries: int = 2,
) -> dict:
    """
    Upload a PDF document to Meta WhatsApp Cloud API and send a document message.
    Never hardcodes credentials; returns structured status without exposing secrets.
    """
    norm_phone = _normalize_phone(phone)
    if not norm_phone:
        return {"ok": False, "error": "Invalid phone number format."}
    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF-"):
        return {"ok": False, "error": "Invalid PDF payload."}
    if len(pdf_bytes) > 100 * 1024 * 1024:
        return {"ok": False, "error": "PDF exceeds 100 MB WhatsApp limit."}

    if idempotency_key:
        cache_key = f"wa_pdf_idem:{idempotency_key}"
        cached = cache.get(cache_key)
        if cached:
            return {**cached, "deduplicated": True}

    token = getattr(settings, "WHATSAPP_ACCESS_TOKEN", None) or os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
    phone_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", None) or os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
    if not token or not phone_id:
        return {"ok": False, "error": "WhatsApp Cloud API credentials not configured."}

    headers = {"Authorization": f"Bearer {token}"}
    media_url = f"https://graph.facebook.com/v19.0/{phone_id}/media"
    msg_url = f"https://graph.facebook.com/v19.0/{phone_id}/messages"

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            up_resp = requests.post(
                media_url,
                headers=headers,
                data={"messaging_product": "whatsapp", "type": "application/pdf"},
                files={"file": (filename, pdf_bytes, "application/pdf")},
                timeout=15,
            )
            if up_resp.status_code >= 400:
                return {"ok": False, "stage": "upload", "status_code": up_resp.status_code, "error": "Media upload failed."}
            media_id = (up_resp.json() or {}).get("id")
            if not media_id:
                return {"ok": False, "stage": "upload", "error": "Missing media ID in upload response."}

            payload = {
                "messaging_product": "whatsapp",
                "to": norm_phone,
                "type": "document",
                "document": {
                    "id": media_id,
                    "filename": filename,
                    **({"caption": caption} if caption else {}),
                },
            }
            msg_resp = requests.post(msg_url, headers={**headers, "Content-Type": "application/json"}, json=payload, timeout=15)
            if msg_resp.status_code >= 400:
                return {"ok": False, "stage": "message", "status_code": msg_resp.status_code, "error": "Message rejected."}
            msg_id = ((msg_resp.json() or {}).get("messages") or [{}])[0].get("id")
            res = {"ok": True, "media_id": media_id, "message_id": msg_id, "filename": filename}
            if idempotency_key:
                cache.set(f"wa_pdf_idem:{idempotency_key}", res, timeout=3600)
            return res
        except requests.Timeout as exc:
            last_err = f"Timeout on attempt {attempt + 1}: {type(exc).__name__}"
        except requests.RequestException as exc:
            return {"ok": False, "error": f"Request failed: {type(exc).__name__}"}

    return {"ok": False, "error": last_err or "Delivery failed after retries."}


_STATUS_RANK = {"not_configured": 0, "pending": 1, "submitted": 2, "sent": 3, "delivered": 4, "read": 5, "failed": 2}


def verify_meta_webhook_signature(raw_body: bytes, signature_header: str, app_secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 header using constant-time HMAC-SHA256 comparison."""
    import hashlib
    import hmac
    if not app_secret or not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def process_whatsapp_status_webhook(payload: dict) -> list[dict]:
    """Idempotently persist Meta Cloud API delivery status events to WhatsAppDocumentDelivery."""
    from datetime import datetime, timezone as dt_timezone
    from django.db import transaction
    from whatsapp.models import WhatsAppDocumentDelivery

    updated = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for st in change.get("value", {}).get("statuses", []):
                wamid = st.get("id")
                new_status = (st.get("status") or "").lower()
                if not wamid or new_status not in _STATUS_RANK:
                    continue
                new_ts = st.get("timestamp")
                new_dt = None
                if new_ts is not None:
                    try:
                        new_dt = datetime.fromtimestamp(int(new_ts), tz=dt_timezone.utc)
                    except (TypeError, ValueError, OSError):
                        new_dt = None

                with transaction.atomic():
                    row = WhatsAppDocumentDelivery.objects.select_for_update().filter(wamid=wamid).first()
                    if not row:
                        updated.append({"wamid": wamid, "ignored": "unknown_wamid"})
                        continue

                    if row.provider_timestamp and new_dt and new_dt < row.provider_timestamp:
                        updated.append({"wamid": wamid, "status": row.status, "ignored": "older_timestamp"})
                        continue
                    if row.status == new_status:
                        updated.append({"wamid": wamid, "status": row.status, "ignored": "duplicate"})
                        continue
                    if new_status == "failed" and _STATUS_RANK.get(row.status, 0) >= _STATUS_RANK["delivered"]:
                        updated.append({"wamid": wamid, "status": row.status, "ignored": "delivered_or_read_cannot_fail"})
                        continue
                    if row.status != "failed" and new_status != "failed" and _STATUS_RANK.get(new_status, 0) < _STATUS_RANK.get(row.status, 0):
                        updated.append({"wamid": wamid, "status": row.status, "ignored": "out_of_order"})
                        continue

                    row.status = new_status
                    if new_dt:
                        row.provider_timestamp = new_dt
                    if new_status == "failed":
                        errs = st.get("errors") or []
                        if errs and isinstance(errs[0], dict):
                            row.error_code = str(errs[0].get("code", ""))[:32]
                            row.error_message = str(errs[0].get("title") or errs[0].get("message") or "")[:255]
                    row.save(update_fields=["status", "provider_timestamp", "error_code", "error_message", "updated_at"])
                    updated.append({"wamid": wamid, "status": row.status, "updated": True})
    return updated
