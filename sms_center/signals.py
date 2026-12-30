import json
import logging
from decimal import Decimal
from typing import Any, Dict, Optional

from django.db import transaction
from django.db.models.signals import post_save

from .models import SMSLog, SMSTemplate
from .sms_service import send_google_sms, send_sms
from .wallet_service import calculate_sms_segments, deduct_sms_credits, refund_sms_credits

logger = logging.getLogger(__name__)


def render_sms_template(template_str: str, context: Dict[str, Any]) -> str:
    rendered = template_str or ""
    for key, value in (context or {}).items():
        rendered = rendered.replace(f"{{{{{key}}}}}", str(value if value is not None else ""))
    return rendered


def _format_amount(value: Any) -> str:
    if value is None:
        return ""
    try:
        val = Decimal(str(value))
        return f"{val:.2f}"
    except Exception:
        return str(value)


def _format_date(value: Any) -> str:
    if not value:
        return ""
    try:
        if hasattr(value, "strftime"):
            return value.strftime("%Y-%m-%d")
        return str(value)[:10]
    except Exception:
        return str(value)


def _get_company_auto_sms_enabled() -> bool:
    try:
        from khataapp.models import CompanySettings

        cs = CompanySettings.objects.first()
        if cs is None:
            return True
        return bool(getattr(cs, "auto_sms_send", True))
    except Exception:
        return True


def _get_enabled_template(template_type: str) -> Optional[SMSTemplate]:
    return (
        SMSTemplate.objects.filter(template_type=template_type, enabled=True).order_by("-id").first()
    )


def _send_for_template(
    template_type: str,
    mobile: str,
    context: Dict[str, Any],
    *,
    user=None,
    idempotency_key: str = "",
) -> None:
    template = _get_enabled_template(template_type)
    if not template:
        SMSLog.objects.create(
            user=user,
            mobile=mobile or "",
            message="",
            template=None,
            status=SMSLog.Status.SKIPPED,
            credits_deducted=0,
            idempotency_key=idempotency_key,
            response=f"No enabled template for type '{template_type}'.",
        )
        return

    company_name = ""
    try:
        from khataapp.models import CompanySettings
        cs = CompanySettings.objects.first()
        if cs:
            company_name = getattr(cs, "company_name", "") or ""
    except Exception:
        pass

    message_ctx = {
        "name": context.get("name", ""),
        "amount": _format_amount(context.get("amount")),
        "invoice_no": context.get("invoice_no", ""),
        "date": _format_date(context.get("date")),
        "company": company_name,
    }
    message = render_sms_template(template.message_text, message_ctx)
    segments, encoding = calculate_sms_segments(message)

    if not _get_company_auto_sms_enabled():
        SMSLog.objects.create(
            user=user,
            mobile=mobile or "",
            message=message,
            template=template,
            status=SMSLog.Status.SKIPPED,
            credits_deducted=0,
            idempotency_key=idempotency_key,
            response="Auto SMS sending is disabled in CompanySettings.",
        )
        return

    # Check and deduct SMS wallet credits if a user is associated
    credits_billed = segments
    sms_tx, central_tx = None, None
    if user and user.is_authenticated:
        try:
            sms_tx, central_tx = deduct_sms_credits(
                user=user,
                credits=credits_billed,
                reference=f"SMS to {mobile}",
                idempotency_key=idempotency_key or f"sms_send_{user.id}_{timezone.now().timestamp()}",
                description=f"Auto SMS dispatch ({template_type})",
            )
        except Exception as e:
            logger.warning("SMS wallet deduction failed: %s", e)
            SMSLog.objects.create(
                user=user,
                mobile=mobile or "",
                message=message,
                template=template,
                status=SMSLog.Status.FAILED,
                credits_deducted=0,
                idempotency_key=idempotency_key or "",
                response=f"Wallet credit deduction blocked: {str(e)}",
            )
            return

    # Dispatch via authoritative SMS service
    result = send_sms(mobile=mobile, text_message=message, purpose=template_type)
    ok = bool(result.get("ok"))

    log = SMSLog.objects.create(
        user=user,
        mobile=mobile or "",
        message=message,
        template=template,
        status=SMSLog.Status.SENT if ok else SMSLog.Status.FAILED,
        credits_deducted=credits_billed if ok else 0,
        wallet_transaction=central_tx,
        idempotency_key=idempotency_key or "",
        provider=str(result.get("provider", "gateway")),
        response=json.dumps(result, ensure_ascii=False, default=str),
    )

    # Automatic refund on failure if deduction had occurred
    if not ok and (sms_tx or central_tx) and user:
        try:
            refund_sms_credits(log, reason="Provider Dispatch Failure")
        except Exception as e:
            logger.error("Failed to auto-refund SMS log %s: %s", log.id, e)


def _safe_mobile(value: Optional[str]) -> str:
    value = (value or "").strip()
    return value


def _handle_order(instance: Any) -> None:
    party = getattr(instance, "party", None)
    mobile = _safe_mobile(getattr(party, "sms_number", "") or getattr(party, "mobile", ""))
    owner = getattr(instance, "owner", None) or (getattr(party, "owner", None) if party else None)
    idempotency_key = f"order_{instance.pk}_{getattr(instance, 'updated_at', getattr(instance, 'created_at', ''))}"

    if not mobile:
        SMSLog.objects.create(
            user=owner,
            mobile="",
            message="",
            template=None,
            status=SMSLog.Status.SKIPPED,
            credits_deducted=0,
            idempotency_key=idempotency_key,
            response="Order has no party mobile/sms_number.",
        )
        return

    context = {
        "name": getattr(party, "name", "") if party else "",
        "amount": None,
        "invoice_no": getattr(instance, "invoice_number", "") or str(getattr(instance, "pk", "")),
        "date": getattr(instance, "created_at", None) or getattr(instance, "order_date", None),
    }
    try:
        if callable(getattr(instance, "total_amount", None)):
            context["amount"] = instance.total_amount()
    except Exception:
        pass
    _send_for_template(
        SMSTemplate.TemplateType.ORDER,
        mobile,
        context,
        user=owner,
        idempotency_key=idempotency_key,
    )


def _handle_invoice(instance: Any) -> None:
    order = getattr(instance, "order", None)
    party = getattr(order, "party", None) if order else None
    owner = getattr(order, "owner", None) or (getattr(party, "owner", None) if party else None)
    mobile = _safe_mobile(getattr(party, "sms_number", "") or getattr(party, "mobile", ""))
    idempotency_key = f"invoice_{instance.pk}_{getattr(instance, 'updated_at', getattr(instance, 'created_at', ''))}"

    if not mobile:
        SMSLog.objects.create(
            user=owner,
            mobile="",
            message="",
            template=None,
            status=SMSLog.Status.SKIPPED,
            credits_deducted=0,
            idempotency_key=idempotency_key,
            response="Invoice has no party mobile/sms_number.",
        )
        return

    context = {
        "name": getattr(party, "name", "") if party else "",
        "amount": getattr(instance, "amount", None),
        "invoice_no": getattr(instance, "number", "") or str(getattr(instance, "pk", "")),
        "date": getattr(instance, "created_at", None),
    }
    _send_for_template(
        SMSTemplate.TemplateType.INVOICE,
        mobile,
        context,
        user=owner,
        idempotency_key=idempotency_key,
    )


def _handle_voucher(instance: Any) -> None:
    party = getattr(instance, "party", None)
    owner = getattr(instance, "owner", None) or (getattr(party, "owner", None) if party else None)
    mobile = _safe_mobile(getattr(party, "sms_number", "") or getattr(party, "mobile", ""))
    idempotency_key = f"voucher_{instance.pk}_{getattr(instance, 'date', '')}"

    if not mobile:
        SMSLog.objects.create(
            user=owner,
            mobile="",
            message="",
            template=None,
            status=SMSLog.Status.SKIPPED,
            credits_deducted=0,
            idempotency_key=idempotency_key,
            response="Voucher has no party mobile/sms_number.",
        )
        return

    context = {
        "name": getattr(party, "name", "") if party else "",
        "amount": getattr(instance, "total_amount", None),
        "invoice_no": str(getattr(instance, "invoice_no", "") or getattr(instance, "pk", "")),
        "date": getattr(instance, "date", None),
    }
    _send_for_template(
        SMSTemplate.TemplateType.VOUCHER,
        mobile,
        context,
        user=owner,
        idempotency_key=idempotency_key,
    )


def _handle_billing(instance: Any) -> None:
    user = getattr(instance, "user", None)
    mobile = _safe_mobile(getattr(user, "mobile", ""))
    idempotency_key = f"billing_{instance.pk}_{getattr(instance, 'created_at', '')}"

    if not mobile:
        SMSLog.objects.create(
            user=user,
            mobile="",
            message="",
            template=None,
            status=SMSLog.Status.SKIPPED,
            credits_deducted=0,
            idempotency_key=idempotency_key,
            response="Billing invoice has no user mobile.",
        )
        return

    context = {
        "name": getattr(user, "username", "") or getattr(user, "email", "") if user else "",
        "amount": getattr(instance, "amount", None),
        "invoice_no": getattr(instance, "invoice_number", "") or str(getattr(instance, "pk", "")),
        "date": getattr(instance, "created_at", None),
    }
    _send_for_template(
        SMSTemplate.TemplateType.BILLING,
        mobile,
        context,
        user=user,
        idempotency_key=idempotency_key,
    )


def _connect() -> None:
    try:
        from commerce.models import Invoice as CommerceInvoice
        from commerce.models import Order as CommerceOrder
        from commerce.models import SalesVoucher
        from billing.models import BillingInvoice
    except Exception:
        logger.exception("sms_center: failed to import senders for signal registration")
        return

    def _on_created(handler):
        def _wrapper(sender, instance, created, **kwargs):
            if not created:
                return
            transaction.on_commit(lambda: handler(instance))

        return _wrapper

    post_save.connect(_on_created(_handle_order), sender=CommerceOrder, dispatch_uid="sms_center_order_create")
    post_save.connect(_on_created(_handle_invoice), sender=CommerceInvoice, dispatch_uid="sms_center_invoice_create")
    post_save.connect(_on_created(_handle_voucher), sender=SalesVoucher, dispatch_uid="sms_center_voucher_create")
    post_save.connect(_on_created(_handle_billing), sender=BillingInvoice, dispatch_uid="sms_center_billing_create")


_connect()
