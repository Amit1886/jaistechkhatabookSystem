from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponse
from rest_framework import decorators, permissions, response, status, viewsets
from rest_framework.decorators import api_view, permission_classes
import json
import hashlib
import logging

from .models import DailyCashSummary, PaymentTransaction, TenantPaymentGatewayConfig, PaymentWebhookEventLog
from .serializers import DailyCashSummarySerializer, PaymentTransactionSerializer
from .services.gateway import create_razorpay_order_placeholder
from .services.gateway_manager import (
    instantiate_adapter,
    settle_gateway_payment,
    SecurityViolationError,
)
from .services.crypto import decrypt_gateway_credentials

logger = logging.getLogger("payments.webhook")


class PaymentTransactionViewSet(viewsets.ModelViewSet):
    queryset = PaymentTransaction.objects.select_related("order", "user").all()
    serializer_class = PaymentTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)

    @decorators.action(detail=False, methods=["post"])
    def razorpay_create(self, request):
        payload = create_razorpay_order_placeholder(request.data.get("amount"))
        return response.Response(payload)


class DailyCashSummaryViewSet(viewsets.ModelViewSet):
    queryset = DailyCashSummary.objects.select_related("cashier").all()
    serializer_class = DailyCashSummarySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return super().get_queryset().filter(cashier=self.request.user)


@csrf_exempt
@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def razorpay_webhook(request, vendor_id: int):
    """Canonical Razorpay webhook for POS and secure payment links."""
    from vendors.models import Vendor
    from .services.settlement import PaymentError, settle_razorpay_webhook

    vendor = Vendor.objects.select_related("owner").filter(id=vendor_id, is_active=True).first()
    if not vendor or not vendor.owner_id:
        return response.Response({"ok": False}, status=status.HTTP_404_NOT_FOUND)
    try:
        txn = settle_razorpay_webhook(
            owner=vendor.owner,
            raw_body=request.body or b"",
            signature=request.headers.get("X-Razorpay-Signature", ""),
            event_id=request.headers.get("X-Razorpay-Event-Id", ""),
        )
    except PaymentError as exc:
        return response.Response({"ok": False, "detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return response.Response({"ok": True, "status": "ignored" if txn is None else txn.status})


@csrf_exempt
def tenant_gateway_webhook(request, webhook_token: str):
    """
    POST /api/v1/payments/gateway/webhook/<webhook_token>/
    Unified, cryptographically-secure webhook receiver for multi-tenant gateways.
    Supports Razorpay, PhonePe, Paytm, PayU, and Cashfree.
    """
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "Method not allowed"}, status=405)

    config = TenantPaymentGatewayConfig.objects.filter(webhook_token=webhook_token, is_active=True).first()
    if not config:
        logger.warning("Inbound webhook rejected: invalid or inactive token '%s'", webhook_token)
        return JsonResponse({"ok": False, "error": "Gateway configuration not found"}, status=404)

    raw_body = request.body or b""
    headers = {k: v for k, v in request.headers.items()}

    # Parse incoming payload
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        payload = request.POST.dict()

    # Extract event identifier & payload hash
    event_id = (
        headers.get("X-Razorpay-Event-Id")
        or payload.get("event_id")
        or payload.get("order_id")
        or payload.get("orderId")
        or payload.get("merchantTransactionId")
        or payload.get("txnid")
        or hashlib.md5(raw_body).hexdigest()
    )
    payload_hash = hashlib.sha256(raw_body).hexdigest()

    # Idempotency check: unique constraint on (gateway_config, event_id)
    existing_log = PaymentWebhookEventLog.objects.filter(gateway_config=config, event_id=event_id).first()
    if existing_log and existing_log.processed:
        logger.info("Duplicate webhook event '%s' for Tenant %s already processed. Acknowledging 200.", event_id, config.tenant_id)
        return JsonResponse({"ok": True, "duplicate": True})

    # Instantiate provider adapter & verify cryptographic signature
    try:
        adapter = instantiate_adapter(config)
        creds = decrypt_gateway_credentials(config.encrypted_credentials)
        webhook_secret = creds.get("webhook_secret") or creds.get("secret_key") or creds.get("key_secret") or ""

        is_valid = adapter.verify_webhook_signature(raw_body, headers, webhook_secret)
        if not is_valid:
            logger.warning("Cryptographic webhook signature verification FAILED for Tenant %s Provider %s", config.tenant_id, config.provider)
            PaymentWebhookEventLog.objects.create(
                gateway_config=config,
                tenant=config.tenant,
                provider=config.provider,
                event_id=event_id,
                payload_hash=payload_hash,
                processed=False,
                response_code=400,
            )
            return JsonResponse({"ok": False, "error": "Invalid webhook signature"}, status=400)

        # Signature is verified; determine payment outcome and IDs
        provider_payment_id = ""
        gateway_order_id = ""
        status_norm = "pending"

        if config.provider == TenantPaymentGatewayConfig.Provider.RAZORPAY:
            event = payload.get("event", "")
            payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
            provider_payment_id = payment_entity.get("id", "")
            gateway_order_id = payment_entity.get("order_id", "")
            if event == "payment.captured":
                status_norm = "success"
            elif event == "payment.failed":
                status_norm = "failed"

        elif config.provider == TenantPaymentGatewayConfig.Provider.PHONEPE:
            code = payload.get("code")
            data_dict = payload.get("data", {})
            provider_payment_id = data_dict.get("transactionId", "")
            gateway_order_id = data_dict.get("merchantTransactionId", "")
            status_norm = "success" if code == "PAYMENT_SUCCESS" else "failed"

        elif config.provider == TenantPaymentGatewayConfig.Provider.PAYTM:
            body = payload.get("body", {})
            res_code = body.get("resultInfo", {}).get("resultStatus")
            gateway_order_id = body.get("orderId", "")
            provider_payment_id = body.get("txnId", "")
            status_norm = "success" if res_code == "TXN_SUCCESS" else "failed"

        elif config.provider == TenantPaymentGatewayConfig.Provider.PAYU:
            gateway_order_id = payload.get("txnid", "")
            provider_payment_id = payload.get("mihpayid", "")
            status_norm = "success" if payload.get("status") == "success" else "failed"

        elif config.provider == TenantPaymentGatewayConfig.Provider.CASHFREE:
            data = payload.get("data", {})
            gateway_order_id = data.get("order", {}).get("order_id", "")
            payment_info = data.get("payment", {})
            provider_payment_id = str(payment_info.get("cf_payment_id", ""))
            payment_status = payment_info.get("payment_status")
            status_norm = "success" if payment_status == "SUCCESS" else "failed"

        # Atomically settle transaction
        settle_gateway_payment(
            gateway_config=config,
            provider_payment_id=provider_payment_id,
            gateway_order_id=gateway_order_id,
            event_id=event_id,
            raw_payload=payload,
            status=status_norm,
        )

        # Record audit log
        PaymentWebhookEventLog.objects.update_or_create(
            gateway_config=config,
            event_id=event_id,
            defaults={
                "tenant": config.tenant,
                "provider": config.provider,
                "payload_hash": payload_hash,
                "processed": True,
                "response_code": 200,
            }
        )
        return JsonResponse({"ok": True, "status": status_norm})

    except SecurityViolationError as sec_err:
        logger.critical("Security violation in webhook settlement: %s", sec_err)
        return JsonResponse({"ok": False, "error": "Security validation failed"}, status=403)
    except Exception as exc:
        logger.error("Error processing gateway webhook: %s", exc)
        return JsonResponse({"ok": False, "error": str(exc)}, status=500)


# ==============================================================================
# UNIVERSAL PAYMENT ORCHESTRATION REST APIS (PHASE 4)
# ==============================================================================
@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def api_available_payment_gateways(request):
    """
    GET /api/v1/payments/gateways/available/
    Returns active, verified gateway providers and methods for the authenticated tenant.
    """
    from .services.payment_orchestrator import UniversalPaymentOrchestrator
    currency = request.GET.get("currency", "INR")
    country = request.GET.get("country", "IN")
    methods = UniversalPaymentOrchestrator.get_eligible_payment_methods(
        user=request.user,
        currency=currency,
        country=country
    )
    return response.Response({
        "ok": True,
        "currency": currency,
        "country": country,
        "payment_methods": methods
    })


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def api_initiate_checkout(request):
    """
    POST /api/v1/payments/checkout/
    Universal server-side checkout session initiator for POS, Invoices, and Mobile App.
    """
    from .services.payment_orchestrator import UniversalPaymentOrchestrator
    amount_raw = request.data.get("amount")
    currency = request.data.get("currency", "INR")
    invoice_id = request.data.get("invoice_id")
    preferred_provider = request.data.get("provider")
    channel = request.data.get("channel", "api")

    try:
        from decimal import Decimal
        amount = Decimal(str(amount_raw))
    except Exception:
        return response.Response({"ok": False, "error": "Invalid amount."}, status=status.HTTP_400_BAD_REQUEST)

    invoice = None
    if invoice_id:
        from commerce.models import Invoice
        invoice = Invoice.objects.filter(id=invoice_id).first()

    try:
        res = UniversalPaymentOrchestrator.initiate_checkout(
            amount=amount,
            currency=currency,
            invoice=invoice,
            preferred_provider=preferred_provider,
            user=request.user,
            channel=channel,
        )
        return response.Response({"ok": True, **res})
    except Exception as exc:
        return response.Response({"ok": False, "error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def api_transaction_status(request, transaction_id: int):
    """
    GET /api/v1/payments/transactions/{id}/status/
    Fetches real-time transaction state and performs provider reconciliation.
    """
    from .services.payment_orchestrator import UniversalPaymentOrchestrator
    res = UniversalPaymentOrchestrator.reconcile_transaction(transaction_id)
    return response.Response({"ok": res.get("success", False), **res})


