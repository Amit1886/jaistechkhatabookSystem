"""Authoritative payment settlement for merchant-owned Razorpay payments."""
from __future__ import annotations

import hashlib
import hmac
import json
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from commerce.models import Invoice, Payment
from payments.models import PaymentTransaction


class PaymentError(ValueError):
    pass


def _money(value: Any) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _refund_entity(body: dict) -> dict:
    return (((body.get("payload") or {}).get("refund") or {}).get("entity") or {})


def _active_paid_total(invoice: Invoice) -> Decimal:
    """Payment is append-only: refunds are negative canonical payments."""
    from django.db.models import Sum

    return _money(
        invoice.payments.filter(is_deleted=False).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )


def gateway_for_owner(owner, channel: str):
    """Resolve only this merchant's active Razorpay configuration via runtime bridge."""
    from payments.services.vendor_bridge import VendorGatewayBridgeService
    from storefront.store_views import gateway_enabled_for

    # First attempt resolution via new multi-tenant gateway bridge
    runtime_gw = VendorGatewayBridgeService.get_runtime_gateway_for_owner(owner, channel)
    if runtime_gw:
        return runtime_gw

    # Fallback to direct legacy query if runtime bridge found no tenant config
    from vendors.models import VendorPaymentGatewayConfig
    gateway = (
        VendorPaymentGatewayConfig.objects.filter(
            vendor__owner=owner, provider="razorpay", is_active=True
        ).select_related("vendor").first()
    )
    if not gateway or not gateway_enabled_for(gateway, channel):
        return None
    return gateway


def create_razorpay_intent(*, owner, invoice: Invoice, amount, channel: str, idempotency_key: str, platform_order=None):
    """Create one pending intent bound to the exact owner, invoice and amount."""
    amount = _money(amount)
    if invoice.order.owner_id != owner.id:
        raise PaymentError("Invoice does not belong to this merchant.")
    if invoice.status == "paid" or amount <= 0 or amount != _money(invoice.amount):
        raise PaymentError("Invoice is not eligible for this payment amount.")
    gateway = gateway_for_owner(owner, channel)
    if not gateway:
        raise PaymentError("No active Razorpay gateway is enabled for this channel.")

    with transaction.atomic():
        existing = PaymentTransaction.objects.select_for_update().filter(idempotency_key=idempotency_key).first()
        if existing:
            if existing.user_id != owner.id or existing.invoice_id != invoice.id or existing.amount != amount:
                raise PaymentError("Idempotency key does not match this checkout.")
            return existing, {"key_id": (gateway.config or {}).get("key_id"), "order_id": existing.gateway_order_id, "amount": int(amount * 100), "currency": existing.currency}

        txn = PaymentTransaction.objects.create(
            order=platform_order,
            invoice=invoice,
            user=owner,
            mode=PaymentTransaction.Mode.RAZORPAY,
            provider="razorpay",
            status=PaymentTransaction.Status.PENDING,
            amount=amount,
            currency="INR",
            idempotency_key=idempotency_key,
            payload={"channel": channel, "invoice_amount": str(amount)},
        )
        from types import SimpleNamespace
        from storefront.services.payments.razorpay import initiate_razorpay_payment
        result = initiate_razorpay_payment(
            order=SimpleNamespace(id=txn.id, order_number=invoice.number, total_amount=amount),
            config=gateway.config or {},
        )
        provider_order = result.get("razorpay_order") or {}
        if not result.get("ok") or not provider_order.get("id"):
            txn.status = PaymentTransaction.Status.FAILED
            txn.payload = {"channel": channel, "failure": "intent_creation_failed"}
            txn.save(update_fields=["status", "payload"])
            raise PaymentError("Gateway order could not be created.")
        txn.gateway_order_id = str(provider_order["id"])
        txn.external_ref = txn.gateway_order_id
        txn.save(update_fields=["gateway_order_id", "external_ref"])
        return txn, {"key_id": result.get("key_id"), "order_id": txn.gateway_order_id, "amount": provider_order.get("amount"), "currency": provider_order.get("currency") or "INR"}


@transaction.atomic
def record_browser_signature(*, transaction_id: int, owner, order_id: str, payment_id: str, signature: str) -> PaymentTransaction:
    """Validate checkout proof but intentionally do not settle accounting."""
    txn = PaymentTransaction.objects.select_for_update().select_related("invoice").get(id=transaction_id, user=owner)
    if txn.provider != "razorpay" or not txn.gateway_order_id or txn.gateway_order_id != str(order_id):
        raise PaymentError("Gateway order does not match this payment intent.")
    gateway = gateway_for_owner(owner, str((txn.payload or {}).get("channel") or ""))
    secret = str((gateway.config if gateway else {}).get("key_secret") or "")
    expected = hmac.new(secret.encode("utf-8"), f"{txn.gateway_order_id}|{payment_id}".encode("utf-8"), hashlib.sha256).hexdigest() if secret else ""
    if not expected or not hmac.compare_digest(expected, str(signature)):
        raise PaymentError("Invalid gateway checkout signature.")
    txn.provider_payment_id = str(payment_id)
    txn.save(update_fields=["provider_payment_id"])
    return txn


def settle_razorpay_webhook(*, owner, raw_body: bytes, signature: str, event_id: str = "") -> PaymentTransaction | None:
    """Verify raw-body HMAC then apply an event exactly once, atomically."""
    # Webhook authentication must continue to work if a merchant turns a sales
    # channel off after an order was already initiated.  Channel authorization
    # is enforced at intent creation; here we only need the same merchant's key.
    from vendors.models import VendorPaymentGatewayConfig
    gateway = VendorPaymentGatewayConfig.objects.filter(
        vendor__owner=owner, provider="razorpay", is_active=True
    ).select_related("vendor").first()
    secret = str((gateway.config if gateway else {}).get("webhook_secret") or "")
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest() if secret else ""
    if not expected or not hmac.compare_digest(expected, signature or ""):
        raise PaymentError("Invalid webhook signature.")
    try:
        body = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise PaymentError("Invalid webhook payload.") from exc
    event = str(body.get("event") or "")
    event_key = event_id or hashlib.sha256(raw_body).hexdigest()

    # Razorpay refund events identify the original payment in
    # payload.refund.entity.payment_id; they do not use the checkout order as
    # their accounting identity.  Resolve by owner + original provider payment
    # ID, never by browser input or a cross-tenant invoice reference.
    refund = _refund_entity(body)
    if event in {"payment.refunded", "refund.processed"}:
        original_payment_id = str(refund.get("payment_id") or "")
        refund_id = str(refund.get("id") or "")
        refund_status = str(refund.get("status") or "").lower()
        if not original_payment_id or not refund_id or refund_status not in {"processed", "completed"}:
            raise PaymentError("Invalid refund payload.")
        refund_amount = _money(Decimal(str(refund.get("amount") or 0)) / Decimal("100"))
        refund_currency = str(refund.get("currency") or "").upper()
        with transaction.atomic():
            txn = PaymentTransaction.objects.select_for_update().select_related("invoice", "invoice__order").filter(
                user=owner, provider="razorpay", provider_payment_id=original_payment_id
            ).first()
            if not txn or txn.status not in {PaymentTransaction.Status.SUCCESS, PaymentTransaction.Status.REFUNDED}:
                return None
            if not txn.invoice_id or refund_amount <= 0 or refund_currency != txn.currency:
                raise PaymentError("Refund amount or currency does not match the original payment.")
            payload = dict(txn.payload or {})
            refunds = list(payload.get("refunds") or [])
            if any(str(item.get("id")) == refund_id or str(item.get("event_id")) == event_key for item in refunds):
                return txn
            refunded_total = sum((_money(item.get("amount") or 0) for item in refunds), Decimal("0.00"))
            if refund_amount > txn.amount - refunded_total:
                raise PaymentError("Refund exceeds the captured payment amount.")
            invoice = txn.invoice
            Payment.objects.get_or_create(
                invoice=invoice,
                reference=f"refund:{refund_id}",
                defaults={
                    "amount": -refund_amount,
                    "method": "Razorpay Refund",
                    "note": f"Verified Razorpay refund of {original_payment_id}",
                },
            )
            refunds.append({"id": refund_id, "event_id": event_key, "amount": str(refund_amount), "currency": refund_currency})
            payload["refunds"] = refunds
            payload["refunded_total"] = str(refunded_total + refund_amount)
            txn.payload = payload
            txn.provider_event_id = event_key
            txn.status = (
                PaymentTransaction.Status.REFUNDED
                if refunded_total + refund_amount == txn.amount
                else PaymentTransaction.Status.SUCCESS
            )
            invoice.status = "paid" if _active_paid_total(invoice) >= _money(invoice.amount) else "unpaid"
            invoice.save(update_fields=["status"])
            txn.save(update_fields=["payload", "provider_event_id", "status"])
            return txn

    entity = (((body.get("payload") or {}).get("payment") or {}).get("entity") or {})
    order_id, payment_id = str(entity.get("order_id") or ""), str(entity.get("id") or "")
    with transaction.atomic():
        txn = PaymentTransaction.objects.select_for_update().select_related("invoice", "invoice__order").filter(user=owner, gateway_order_id=order_id).first()
        if not txn:
            return None
        if txn.provider_event_id == event_key or txn.status == PaymentTransaction.Status.SUCCESS:
            return txn
        amount = _money(Decimal(str(entity.get("amount") or 0)) / Decimal("100"))
        currency = str(entity.get("currency") or "INR").upper()
        if amount != txn.amount or currency != txn.currency:
            txn.status = PaymentTransaction.Status.FAILED
            txn.save(update_fields=["status"])
            return txn
        txn.provider_event_id, txn.provider_payment_id = event_key, payment_id
        if event in {"payment.captured", "order.paid"} and str(entity.get("status") or "").lower() == "captured":
            invoice = txn.invoice
            if not invoice:
                raise PaymentError("Payment intent has no invoice.")
            # Self-checkout creates an unpaid commerce invoice before the
            # gateway is opened.  Complete its stock/order/session work inside
            # this verified, idempotent transaction only; browser callbacks
            # can never reach this branch.
            session_id = (txn.payload or {}).get("self_checkout_session_id")
            if session_id:
                from selfcheckout.services import finalize_gateway_checkout
                finalize_gateway_checkout(
                    session_id=int(session_id), owner=owner, invoice=invoice,
                    payment_reference=payment_id or txn.gateway_order_id,
                )
            Payment.objects.get_or_create(
                invoice=invoice, reference=payment_id or txn.gateway_order_id,
                defaults={"amount": txn.amount, "method": "Razorpay", "note": "Verified Razorpay webhook"},
            )
            invoice.status = "paid"
            invoice.save(update_fields=["status"])
            payment_link_id = (txn.payload or {}).get("payment_link_id")
            if payment_link_id:
                from portal.models import PaymentLink
                PaymentLink.objects.filter(id=payment_link_id, invoice=invoice).update(
                    status=PaymentLink.Status.PAID, paid_at=timezone.now(), reference=payment_id[:120]
                )
            if invoice.order.status == "pending":
                invoice.order.status = "accepted"
                invoice.order.save(update_fields=["status"])
            txn.status, txn.settled_at = PaymentTransaction.Status.SUCCESS, timezone.now()
        elif event == "payment.failed":
            txn.status = PaymentTransaction.Status.FAILED
        else:
            return txn
        txn.save(update_fields=["provider_event_id", "provider_payment_id", "status", "settled_at"])
        return txn
