from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import hmac
import json
import logging
import requests

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from billing.models import PaymentGateway
from billing.views import _razorpay_credentials, _razorpay_verify_signature
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder, WalletSettings
from wallet.services import (
    get_or_create_central_wallet,
    get_wallet_balance,
    create_wallet_recharge_order,
    settle_wallet_recharge_order,
    get_service_usage_summary,
    reconcile_wallet,
    credit_wallet,
    debit_wallet,
    refund_wallet,
)
from wallet.demo_provider import catalog as demo_service_catalog, execute_demo

logger = logging.getLogger(__name__)


@login_required
def central_wallet_dashboard(request):
    """
    Central Wallet Unified Workspace:
    - Overview with balance, totals, low balance indicator
    - Add Money with payment methods & gateway checkout
    - Transaction history with filters, search, and pagination
    - Service usage breakdown
    - Recharge history with receipts
    - Wallet settings (thresholds, spending limits)
    """
    user = request.user
    wallet = get_or_create_central_wallet(user)
    bal_data = get_wallet_balance(user)

    # Active payment gateway for recharge
    gateway = PaymentGateway.objects.filter(active=True).first()

    # Search & filters for transactions
    q = (request.GET.get("q") or "").strip()
    entry_type = (request.GET.get("entry_type") or "").strip()
    service_code = (request.GET.get("service") or "").strip()
    status = (request.GET.get("status") or "").strip()

    tx_qs = WalletTransaction.objects.filter(wallet=wallet)
    if q:
        tx_qs = tx_qs.filter(
            Q(reference__icontains=q)
            | Q(idempotency_key__icontains=q)
            | Q(description__icontains=q)
            | Q(service_tx_id__icontains=q)
        )
    if entry_type:
        tx_qs = tx_qs.filter(entry_type=entry_type)
    if service_code:
        tx_qs = tx_qs.filter(service_code=service_code)
    if status:
        tx_qs = tx_qs.filter(status=status)

    paginator = Paginator(tx_qs, 25)
    page_num = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_num)

    # Recharges
    recharges = WalletRechargeOrder.objects.filter(user=user).order_by("-created_at")[:20]
    pending_recharges_count = WalletRechargeOrder.objects.filter(
        user=user, status=WalletRechargeOrder.Status.PENDING
    ).count()

    # Service Usage Aggregation
    usage_summary = get_service_usage_summary(user)

    # Settings
    settings_obj, _ = WalletSettings.objects.get_or_create(wallet=wallet, user=user)

    # Reconciliation check
    recon = reconcile_wallet(user)

    context = {
        "wallet": wallet,
        "balance_data": bal_data,
        "gateway": gateway,
        "transactions": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "entry_type": entry_type,
        "service_code": service_code,
        "status_filter": status,
        "recharges": recharges,
        "pending_recharges_count": pending_recharges_count,
        "usage_summary": usage_summary,
        "wallet_settings": settings_obj,
        "reconciled": recon["is_reconciled"],
        "service_choices": WalletTransaction.ServiceCode.choices,
        "entry_choices": WalletTransaction.EntryType.choices,
        "status_choices": WalletTransaction.Status.choices,
        "demo_services": demo_service_catalog(),
    }
    return render(request, "wallet/central_dashboard.html", context)


@login_required
@require_POST
def demo_service_execute(request):
    """Execute a non-financial Demo Provider workflow; never touches the wallet."""
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else request.POST.dict()
        if not isinstance(payload, dict):
            raise ValueError("Invalid request payload.")
        result = execute_demo(
            user_id=request.user.id,
            service_code=str(payload.pop("service", "")).strip(),
            payload=payload,
            idempotency_key=str(request.headers.get("Idempotency-Key") or payload.pop("idempotency_key", "")).strip(),
        )
        return JsonResponse(result)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
@require_POST
def wallet_recharge_checkout(request):
    """
    Initiates a recharge order for the central wallet.
    Interacts with active Razorpay payment gateway to generate a real gateway order.
    """
    try:
        amount_str = request.POST.get("amount") or "0"
        amount_rupees = Decimal(amount_str)
        if amount_rupees < Decimal("10.00"):
            return JsonResponse({"ok": False, "error": "Minimum recharge amount is ₹10.00."}, status=400)

        gateway = PaymentGateway.objects.filter(provider="razorpay", active=True).first()
        if not gateway:
            return JsonResponse({
                "ok": False,
                "error": "Payment gateway is not configured or inactive. Please contact support."
            }, status=503)

        try:
            key_id, key_secret = _razorpay_credentials(gateway)
        except Exception as exc:
            return JsonResponse({
                "ok": False,
                "error": f"Payment gateway credentials error: {str(exc)}"
            }, status=503)

        method = request.POST.get("payment_method") or WalletRechargeOrder.PaymentMethod.UPI
        order = create_wallet_recharge_order(request.user, amount_rupees, payment_method=method)

        # Attempt real Razorpay order creation via REST API
        razorpay_order_id = ""
        order_payload = {
            "amount": order.total_amount_paise,
            "currency": "INR",
            "receipt": order.order_number,
            "notes": {
                "order_number": order.order_number,
                "wallet_id": str(order.wallet_id),
                "user_id": str(request.user.id),
                "type": "wallet_recharge",
            },
        }

        try:
            resp = requests.post(
                "https://api.razorpay.com/v1/orders",
                auth=(key_id, key_secret),
                json=order_payload,
                timeout=8,
            )
            if resp.ok:
                resp_data = resp.json()
                razorpay_order_id = resp_data.get("id") or ""
            else:
                logger.warning("Razorpay order API returned HTTP %s: %s", resp.status_code, resp.text)
        except Exception as net_err:
            logger.warning("Razorpay order API unreachable (%s). Using test-mode simulation if enabled.", net_err)

        # If offline/sandbox/test environment without outbound internet, support fallback test order
        if not razorpay_order_id:
            if settings.RAZORPAY_MODE == "test" or getattr(settings, "DEBUG", False):
                razorpay_order_id = f"order_test_{order.order_number.replace('-', '_')}"
            else:
                return JsonResponse({
                    "ok": False,
                    "error": "Unable to contact payment gateway. Please try again shortly."
                }, status=502)

        order.gateway_order_id = razorpay_order_id
        order.save(update_fields=["gateway_order_id", "updated_at"])

        return JsonResponse({
            "ok": True,
            "order_number": order.order_number,
            "base_amount_rupees": f"{order.base_amount_paise / 100:.2f}",
            "tax_amount_rupees": f"{order.tax_amount_paise / 100:.2f}",
            "total_amount_rupees": f"{order.total_amount_rupees:.2f}",
            "amount_paise": order.total_amount_paise,
            "currency": "INR",
            "payment_method": order.payment_method,
            "razorpay_order_id": razorpay_order_id,
            "razorpay_key_id": key_id,
            "customer_name": request.user.get_full_name() or request.user.username,
            "customer_email": request.user.email or "",
            "customer_contact": getattr(request.user, "phone", "") or "",
            "status": order.status,
        })
    except Exception as e:
        logger.exception("Wallet recharge creation failed: %s", e)
        return JsonResponse({"ok": False, "error": str(e)}, status=400)


@login_required
@require_POST
def wallet_recharge_confirm(request):
    """
    Authoritative settlement endpoint for confirmed recharge transactions.
    Recharge is confirmed ONLY with cryptographically valid HMAC SHA-256 signature.
    Normal users cannot bypass gateway verification or submit manual credits.
    """
    order_number = (request.POST.get("order_number") or "").strip()
    razorpay_order_id = (request.POST.get("razorpay_order_id") or request.POST.get("order_id") or "").strip()
    payment_id = (request.POST.get("razorpay_payment_id") or request.POST.get("payment_id") or "").strip()
    signature = (request.POST.get("razorpay_signature") or request.POST.get("signature") or "").strip()

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.content_type == "application/json"

    def _error_resp(msg, status_code=400):
        if is_ajax:
            return JsonResponse({"ok": False, "error": msg}, status=status_code)
        messages.error(request, msg)
        return redirect("billing:wallet_dashboard")

    if not order_number:
        return _error_resp("Recharge order reference is required.")

    order = get_object_or_404(WalletRechargeOrder, order_number=order_number, user=request.user)

    # Prevent double-processing or settling non-pending orders
    if order.status == WalletRechargeOrder.Status.SUCCESS:
        msg = f"Recharge order #{order.order_number} has already been settled successfully."
        if is_ajax:
            return JsonResponse({"ok": True, "message": msg, "already_settled": True})
        messages.info(request, msg)
        return redirect("billing:wallet_dashboard")

    # Payment ID and signature are strictly mandatory
    if not payment_id or not signature:
        order.status = WalletRechargeOrder.Status.FAILED
        order.save(update_fields=["status", "updated_at"])
        return _error_resp("Missing payment verification details. Payment could not be confirmed.")

    gateway = PaymentGateway.objects.filter(provider="razorpay", active=True).first()
    if not gateway:
        return _error_resp("Payment gateway is not configured or inactive.", status_code=503)

    # Use order.gateway_order_id as the canonical order id for signature verification
    target_order_id = razorpay_order_id or order.gateway_order_id
    if order.gateway_order_id and target_order_id != order.gateway_order_id:
        order.status = WalletRechargeOrder.Status.FAILED
        order.save(update_fields=["status", "updated_at"])
        return _error_resp("Gateway order mismatch detected. Settlement rejected.")

    # Cryptographic signature verification
    valid = _razorpay_verify_signature(gateway, target_order_id, payment_id, signature)
    if not valid:
        order.status = WalletRechargeOrder.Status.FAILED
        order.save(update_fields=["status", "updated_at"])
        logger.warning("Invalid payment signature for recharge order %s", order.order_number)
        return _error_resp("Invalid payment signature. Verification failed.")

    try:
        tx = settle_wallet_recharge_order(order, gateway_payment_id=payment_id, gateway_signature=signature)
        success_msg = f"Recharge successful! ₹{tx.amount_paise / 100:.2f} credited to your Central Wallet."
        if is_ajax:
            return JsonResponse({
                "ok": True,
                "message": success_msg,
                "transaction_id": tx.id,
                "amount_rupees": f"{tx.amount_paise / 100:.2f}",
                "order_number": order.order_number,
            })
        messages.success(request, success_msg)
    except Exception as e:
        logger.exception("Wallet settlement failed: %s", e)
        return _error_resp(f"Recharge settlement failed: {str(e)}")

    return redirect("billing:wallet_dashboard")


@csrf_exempt
@require_POST
def wallet_recharge_webhook(request):
    """
    Razorpay Webhook endpoint for server-to-server recharge settlement.
    Validates X-Razorpay-Signature header against webhook secret or gateway secret.
    """
    webhook_signature = request.headers.get("X-Razorpay-Signature") or ""
    if not webhook_signature:
        return HttpResponse("Missing signature", status=400)

    gateway = PaymentGateway.objects.filter(provider="razorpay", active=True).first()
    if not gateway:
        return HttpResponse("Gateway unconfigured", status=503)

    try:
        _, key_secret = _razorpay_credentials(gateway)
    except Exception:
        return HttpResponse("Gateway credentials error", status=503)

    raw_body = request.body
    secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", None) or key_secret

    expected_sig = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, webhook_signature):
        return HttpResponse("Invalid signature", status=400)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return HttpResponse("Invalid JSON payload", status=400)

    event = payload.get("event")
    payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = payment_entity.get("order_id") or ""
    payment_id = payment_entity.get("id") or ""

    if event in ["payment.captured", "order.paid"] and order_id:
        order = WalletRechargeOrder.objects.filter(gateway_order_id=order_id).first()
        if order and order.status == WalletRechargeOrder.Status.PENDING:
            settle_wallet_recharge_order(order, gateway_payment_id=payment_id, gateway_signature=webhook_signature)
            return HttpResponse("Settled", status=200)

    return HttpResponse("Ignored", status=200)


@login_required
@require_POST
def wallet_settings_update(request):
    """Updates user wallet thresholds and notification settings."""
    user = request.user
    wallet = get_or_create_central_wallet(user)
    settings_obj, _ = WalletSettings.objects.get_or_create(wallet=wallet, user=user)

    threshold_rupees = request.POST.get("low_balance_threshold", "100")
    try:
        threshold_paise = int(Decimal(threshold_rupees) * 100)
        settings_obj.low_balance_threshold_paise = max(0, threshold_paise)
        wallet.low_balance_threshold_paise = max(0, threshold_paise)
        wallet.save(update_fields=["low_balance_threshold_paise", "updated_at"])
    except Exception:
        pass

    settings_obj.low_balance_alert_enabled = request.POST.get("low_balance_alert_enabled") == "on"
    settings_obj.alert_email = (request.POST.get("alert_email") or "").strip()
    settings_obj.alert_mobile = (request.POST.get("alert_mobile") or "").strip()

    limit_rupees = request.POST.get("monthly_spending_limit", "0")
    try:
        settings_obj.monthly_spending_limit_paise = max(0, int(Decimal(limit_rupees) * 100))
    except Exception:
        pass

    settings_obj.save()
    messages.success(request, "Wallet settings updated successfully.")
    return redirect("billing:wallet_dashboard")


@login_required
def wallet_statement_export(request):
    """Exports tenant wallet ledger transactions to a safe CSV file."""
    user = request.user
    wallet = get_or_create_central_wallet(user)
    transactions = WalletTransaction.objects.filter(wallet=wallet).order_by("-created_at")

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="billentra_wallet_statement_{timezone.now():%Y%m%d}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        _("Transaction ID"),
        _("Timestamp"),
        _("Type"),
        _("Service"),
        _("Amount (INR)"),
        _("Balance After (INR)"),
        _("Reference"),
        _("Status"),
        _("Description"),
    ])

    for tx in transactions:
        writer.writerow([
            tx.id,
            tx.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            tx.entry_type.upper(),
            tx.get_service_code_display(),
            f"{tx.amount_paise / 100:.2f}",
            f"{tx.balance_after_paise / 100:.2f}",
            tx.reference or "-",
            tx.status.upper(),
            tx.description,
        ])

    return response

