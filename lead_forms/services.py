"""
lead_forms/services.py — Phase 8 Form submission pipeline
"""
from __future__ import annotations

import json
import logging

from django.db import transaction

logger = logging.getLogger(__name__)


def _get_client_ip(request):
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@transaction.atomic
def submit_form(form, data: dict, request=None) -> dict:
    """
    Process a lead form submission:
    1. Validate required fields
    2. Call ingest_lead() → creates/merges Lead
    3. Create LeadFormSubmission
    4. Auto-assign if configured
    5. Trigger auto-response (WhatsApp/SMS)
    Returns: { lead, submission, created, errors }
    """
    from leads.services import ingest_lead, auto_assign_lead
    from lead_forms.models import LeadFormSubmission

    errors = {}
    fields = list(form.fields.order_by("order"))

    # Validate required fields
    for field in fields:
        if field.required and field.field_type not in ("divider", "heading", "hidden"):
            val = str(data.get(field.field_name) or "").strip()
            if not val:
                errors[field.field_name] = f"{field.label} is required."

    if errors:
        return {"lead": None, "submission": None, "created": False, "errors": errors}

    # Build lead payload
    payload = {
        "source":        "contact_form",
        "name":          data.get("name") or data.get("full_name") or "",
        "mobile":        data.get("mobile") or data.get("phone") or "",
        "email":         data.get("email") or "",
        "city":          data.get("city") or "",
        "state":         data.get("state") or "",
        "country":       data.get("country") or "",
        "company_name":  data.get("company") or data.get("company_name") or "",
        "campaign_id":   form.campaign_id,
        "utm_source":    data.get("utm_source") or "",
        "utm_medium":    data.get("utm_medium") or "",
        "utm_campaign":  data.get("utm_campaign") or "",
        "utm_term":      data.get("utm_term") or "",
        "utm_content":   data.get("utm_content") or "",
        "consent":       bool(data.get("consent", False)),
        "custom_fields": {k: v for k, v in data.items() if k not in (
            "name", "full_name", "mobile", "phone", "email", "city", "state",
            "country", "company", "company_name", "utm_source", "utm_medium",
            "utm_campaign", "utm_term", "utm_content", "consent", "csrfmiddlewaretoken",
        )},
    }
    if form.auto_assign_team:
        payload["assigned_team"] = form.auto_assign_team

    try:
        lead, created = ingest_lead(company=form.company, payload=payload, source="contact_form")
    except Exception as exc:
        logger.exception("LeadForm submit — ingest_lead failed: %s", exc)
        return {"lead": None, "submission": None, "created": False, "errors": {"__all__": str(exc)}}

    # Auto-assign to specific user
    if form.auto_assign_to_id and not lead.assigned_to_id:
        lead.assigned_to = form.auto_assign_to
        lead.save(update_fields=["assigned_to", "updated_at"])

    # Create submission record
    ip = _get_client_ip(request) if request else None
    ua = request.META.get("HTTP_USER_AGENT", "") if request else ""

    submission = LeadFormSubmission.objects.create(
        form=form,
        lead=lead,
        data=data,
        utm_source=data.get("utm_source", ""),
        utm_medium=data.get("utm_medium", ""),
        utm_campaign=data.get("utm_campaign", ""),
        utm_content=data.get("utm_content", ""),
        utm_term=data.get("utm_term", ""),
        referrer=data.get("referrer", ""),
        ip_address=ip,
        user_agent=ua[:500],
        is_duplicate=not created,
    )

    # Increment counter
    from lead_forms.models import LeadForm
    LeadForm.objects.filter(pk=form.pk).update(
        submissions_count=form.submissions_count + 1
    )

    # Auto WhatsApp response
    if form.auto_response_enabled and form.auto_response_template and payload["mobile"]:
        try:
            _send_auto_response(form, lead, payload["mobile"])
        except Exception as exc:
            logger.warning("Auto-response failed: %s", exc)

    # External webhook
    if form.webhook_url:
        try:
            _fire_webhook(form.webhook_url, payload, lead, submission)
        except Exception as exc:
            logger.warning("Form webhook failed: %s", exc)

    return {"lead": lead, "submission": submission, "created": created, "errors": {}}


def _send_auto_response(form, lead, mobile: str):
    """Try WhatsApp, then SMS, then silently skip."""
    msg = form.auto_response_template.replace("{name}", lead.name or "there")
    try:
        from whatsapp.services.message_router import send_text_message
        send_text_message(wa_id=mobile, text=msg)
        return
    except Exception:
        pass
    try:
        from sms_center.services import send_sms
        send_sms(mobile=mobile, message=msg)
    except Exception:
        pass


def _fire_webhook(url: str, payload: dict, lead, submission):
    import urllib.request
    body = json.dumps({
        "event":         "form_submission",
        "submission_id": submission.pk,
        "lead_id":       lead.pk,
        "payload":       payload,
    }).encode()
    req = urllib.request.Request(url, data=body,
                                  headers={"Content-Type": "application/json"},
                                  method="POST")
    urllib.request.urlopen(req, timeout=10)


def generate_embed_code(form) -> str:
    """Generate JS embed snippet."""
    return (
        f'<!-- Lead Form Embed: {form.name} -->\n'
        f'<iframe src="{form.public_url}" '
        f'id="lf-{form.form_key}" '
        f'width="100%" height="600" frameborder="0" '
        f'style="border:none;max-width:700px;border-radius:12px;box-shadow:0 4px 24px rgba(0,0,0,.1);" '
        f'allow="clipboard-write">\n</iframe>'
    )


def generate_qr_code(form) -> bytes:
    """Return PNG bytes for the form's QR code."""
    try:
        import qrcode
        import io
        url  = f"https://yourdomain.com{form.public_url}"
        img  = qrcode.make(url)
        buf  = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except ImportError:
        return b""
