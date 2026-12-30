import json
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import AutoSMSToggleForm, SMSProviderSettingsForm, SMSTemplateForm
from .models import (
    SMSCreditPackage,
    SMSLog,
    SMSProviderSettings,
    SMSRechargeOrder,
    SMSTemplate,
    SMSWallet,
    SMSWalletTransaction,
)
from .sms_service import send_sms
from .wallet_service import (
    calculate_sms_segments,
    create_recharge_order,
    deduct_sms_credits,
    get_or_create_sms_wallet,
    refund_sms_credits,
    settle_recharge_order,
)


def _get_company_settings():
    from khataapp.models import CompanySettings

    cs = CompanySettings.objects.first()
    if cs is None:
        cs = CompanySettings.objects.create()
    return cs


def _global_messaging_admin(request):
    """Global models have no tenant FK: never delegate their mutation to a tenant."""
    return bool(getattr(request.user, "is_superuser", False))


@login_required
def provider_list(request):
    """Safe user-facing view of global gateway status, without credential disclosure."""
    providers = SMSProviderSettings.objects.order_by("provider")
    can_manage = _global_messaging_admin(request)
    form = SMSProviderSettingsForm()
    if request.method == "POST":
        if not can_manage:
            messages.error(request, "Only a global messaging administrator can change provider configuration.")
            return redirect("sms_center:provider_list")
        form = SMSProviderSettingsForm(request.POST)
        if form.is_valid():
            provider = form.save(commit=False)
            provider.created_by = request.user
            provider.updated_by = request.user
            provider.save()
            messages.success(request, "Provider configuration saved. Connection health remains unverified until an approved non-billing check exists.")
            return redirect("sms_center:provider_list")
    return render(request, "sms_center/provider_list.html", {"providers": providers, "form": form, "can_manage": can_manage})


@login_required
def provider_edit(request, provider_id):
    if not _global_messaging_admin(request):
        messages.error(request, "Provider configuration is managed by a global messaging administrator.")
        return redirect("sms_center:provider_list")
    provider = get_object_or_404(SMSProviderSettings, pk=provider_id)
    form = SMSProviderSettingsForm(request.POST or None, instance=provider)
    if request.method == "POST" and form.is_valid():
        provider = form.save(commit=False)
        provider.updated_by = request.user
        provider.save()
        messages.success(request, "Provider configuration updated. Existing secret is retained when the API key is blank.")
        return redirect("sms_center:provider_list")
    return render(request, "sms_center/provider_edit.html", {"provider": provider, "form": form})


@login_required
def template_list(request):
    """Global templates are safe to browse only when enabled; management stays global."""
    can_manage = _global_messaging_admin(request)
    query = (request.GET.get("q") or "").strip()
    selected_type = (request.GET.get("type") or "").strip()
    templates = SMSTemplate.objects.all() if can_manage else SMSTemplate.objects.filter(enabled=True)
    if query:
        templates = templates.filter(Q(title__icontains=query) | Q(message_text__icontains=query))
    if selected_type in {value for value, _label in SMSTemplate.TemplateType.choices}:
        templates = templates.filter(template_type=selected_type)
    templates = templates.order_by("template_type", "title")
    form = SMSTemplateForm()
    if request.method == "POST":
        if not can_manage:
            messages.error(request, "Only a global messaging administrator can create global SMS templates.")
            return redirect("sms_center:template_list")
        form = SMSTemplateForm(request.POST)
        if form.is_valid():
            template = form.save(commit=False)
            template.created_by = request.user
            template.updated_by = request.user
            template.save()
            messages.success(request, "SMS template saved as a local Billentra template. Provider approval is not implied.")
            return redirect("sms_center:template_list")
    return render(request, "sms_center/template_list.html", {"templates": templates, "form": form, "can_manage": can_manage, "query": query, "selected_type": selected_type, "template_types": SMSTemplate.TemplateType.choices})


@login_required
def template_edit(request, template_id):
    if not _global_messaging_admin(request):
        messages.error(request, "Global template editing is restricted to a global messaging administrator.")
        return redirect("sms_center:template_list")
    template = get_object_or_404(SMSTemplate, pk=template_id)
    form = SMSTemplateForm(request.POST or None, instance=template)
    if request.method == "POST" and form.is_valid():
        template = form.save(commit=False)
        template.updated_by = request.user
        template.save()
        messages.success(request, "SMS template updated. Provider/DLT approval status was not changed.")
        return redirect("sms_center:template_list")
    return render(request, "sms_center/template_edit.html", {"template": template, "form": form})


@login_required
def sms_dashboard(request):
    company = _get_company_settings()
    user = request.user

    # Ensure SMS wallet exists for user
    wallet = get_or_create_sms_wallet(user)

    initial = {"auto_sms_send": bool(getattr(company, "auto_sms_send", True))} if company else {"auto_sms_send": True}

    if request.method == "POST" and "auto_sms_send" in request.POST:
        form = AutoSMSToggleForm(request.POST)
        if form.is_valid():
            company.auto_sms_send = form.cleaned_data["auto_sms_send"]
            company.save(update_fields=["auto_sms_send"])
            messages.success(request, "Auto SMS system setting updated successfully.")
            return redirect("sms_center:dashboard")
    else:
        form = AutoSMSToggleForm(initial=initial)

    # Scoped Querysets based on RBAC: Superadmin sees system-wide, normal users see own dispatches
    if user.is_superuser:
        logs_base = SMSLog.objects.select_related("template", "user").all()
        wallet_txns = SMSWalletTransaction.objects.filter(wallet=wallet).order_by("-created_at")[:15]
    else:
        logs_base = SMSLog.objects.select_related("template", "user").filter(
            Q(user=user) | Q(user__isnull=True)
        )
        wallet_txns = SMSWalletTransaction.objects.filter(wallet=wallet).order_by("-created_at")[:15]

    # Filters
    status_filter = request.GET.get("status", "").strip().lower()
    search_query = request.GET.get("q", "").strip()

    logs_qs = logs_base
    if status_filter in [s.value for s in SMSLog.Status]:
        logs_qs = logs_qs.filter(status=status_filter)
    if search_query:
        logs_qs = logs_qs.filter(
            Q(mobile__icontains=search_query)
            | Q(message__icontains=search_query)
            | Q(response__icontains=search_query)
            | Q(user__username__icontains=search_query)
        )

    logs_qs = logs_qs.order_by("-timestamp")

    # Metrics computation
    total_logs_count = logs_base.count()
    sent_count = logs_base.filter(status__in=[SMSLog.Status.SENT, SMSLog.Status.DELIVERED]).count()
    failed_count = logs_base.filter(status=SMSLog.Status.FAILED).count()
    delivery_rate = f"{(sent_count / total_logs_count * 100):.1f}%" if total_logs_count > 0 else "100.0%"

    # Central Wallet Integration
    from wallet.services import get_or_create_central_wallet, get_wallet_balance
    from .wallet_service import get_configured_sms_rate_paise
    central_wallet = get_or_create_central_wallet(user)
    central_bal = get_wallet_balance(user)
    sms_rate_paise = get_configured_sms_rate_paise()
    estimated_sms_capacity = central_bal["balance_paise"] // sms_rate_paise if sms_rate_paise > 0 else 0

    # Pagination
    paginator = Paginator(logs_qs, 25)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    templates = SMSTemplate.objects.all().order_by("template_type", "-enabled", "title")
    credit_packages = SMSCreditPackage.objects.filter(is_active=True).order_by("sort_order", "credits")
    provider_settings = SMSProviderSettings.objects.filter(is_active=True).first()

    return render(
        request,
        "sms_center/dashboard.html",
        {
            "form": form,
            "company": company,
            "wallet": wallet,
            "central_wallet": central_wallet,
            "central_balance_rupees": central_bal["balance_rupees"],
            "central_balance_paise": central_bal["balance_paise"],
            "sms_rate_paise": sms_rate_paise,
            "estimated_sms_capacity": estimated_sms_capacity,
            "wallet_transactions": wallet_txns,
            "credit_packages": credit_packages,
            "provider_settings": provider_settings,
            "templates": templates,
            "page_obj": page_obj,
            "selected_status": status_filter,
            "search_query": search_query,
            "metrics": {
                "total_sms": total_logs_count,
                "sent_count": sent_count,
                "failed_count": failed_count,
                "delivery_rate": delivery_rate,
                "balance_credits": wallet.balance_credits,
                "purchased_credits": wallet.total_purchased_credits,
                "consumed_credits": wallet.total_consumed_credits,
                "refunded_credits": wallet.total_failed_refunded_credits,
            },
        },
    )


@login_required
@require_POST
def create_recharge_checkout(request):
    """Initiates an SMS credit package recharge order."""
    pkg_id = request.POST.get("package_id")
    if not pkg_id:
        return JsonResponse({"ok": False, "error": "Missing package selection."}, status=400)

    try:
        order = create_recharge_order(request.user, int(pkg_id))
        return JsonResponse({
            "ok": True,
            "order_number": order.order_number,
            "credits": order.credits,
            "base_amount": str(order.base_amount),
            "tax_amount": str(order.tax_amount),
            "total_amount": str(order.total_amount),
            "currency": order.currency,
            "status": order.status,
        })
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)


@login_required
def confirm_recharge_payment(request):
    """
    Finalizes verified payment confirmation from gateway.
    Supports POST for payment settlement, or GET redirect to SMS dashboard if visited directly.
    Credits the Central Wallet in paise and marks the order settled.
    """
    if request.method == "GET":
        return redirect("sms_center:dashboard")

    order_number = request.POST.get("order_number")
    payment_id = request.POST.get("payment_id") or f"pay_mock_{timezone.now():%Y%m%d%H%M%S}"

    if not order_number:
        messages.error(request, "Order reference missing.")
        return redirect("sms_center:dashboard")

    order = SMSRechargeOrder.objects.filter(order_number=order_number, user=request.user).first()
    if not order:
        messages.error(request, f"Recharge order '{order_number}' not found or belongs to another account.")
        return redirect("sms_center:dashboard")

    if order.status in ("paid", "success"):
        messages.info(request, f"Recharge order '{order_number}' has already been settled.")
        return redirect("sms_center:dashboard")

    try:
        sms_tx, central_tx = settle_recharge_order(order, gateway_payment_id=payment_id)
        messages.success(request, f"Recharge successful! ₹{order.base_amount} credited to your Central Wallet.")
    except Exception as e:
        messages.error(request, f"Recharge settlement failed: {str(e)}")

    return redirect("sms_center:dashboard")


@login_required
def test_sms_dispatch(request):
    """Authoritative interactive test dispatch modal endpoint."""
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST required."}, status=405)

    mobile = request.POST.get("mobile", "").strip()
    message = request.POST.get("message", "").strip()

    if not mobile or not message:
        return JsonResponse({"ok": False, "error": "Mobile number and message text are required."}, status=400)

    from .wallet_service import calculate_sms_charge_paise, deduct_sms_credits
    from wallet.services import get_or_create_central_wallet, get_wallet_balance
    segments, charge_paise, encoding = calculate_sms_charge_paise(message)
    wallet = get_or_create_sms_wallet(request.user)
    central_bal = get_wallet_balance(request.user)

    # Check either SMS credits or Central Wallet balance
    if wallet.balance_credits < segments and central_bal["balance_paise"] < charge_paise:
        return JsonResponse({
            "ok": False,
            "error": f"Insufficient balance. Required: ₹{charge_paise/100:.2f} or {segments} SMS credits. Central Wallet has ₹{central_bal['balance_rupees']:.2f}.",
        }, status=400)

    # Perform debit first
    try:
        sms_tx, central_tx = deduct_sms_credits(
            user=request.user,
            credits=segments,
            reference=f"Test SMS to {mobile}",
            idempotency_key=f"test_sms_{request.user.id}_{int(timezone.now().timestamp()*1000)}",
            description="Manual test SMS dispatch",
            charge_paise=charge_paise,
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": f"Wallet debit failed: {str(e)}"}, status=400)

    # Perform dispatch through standard route
    result = send_sms(mobile=mobile, text_message=message, purpose="test")
    ok = bool(result.get("ok"))

    log = SMSLog.objects.create(
        user=request.user,
        mobile=mobile,
        message=message,
        status=SMSLog.Status.SENT if ok else SMSLog.Status.FAILED,
        credits_deducted=segments if ok else 0,
        wallet_transaction=central_tx,
        provider=str(result.get("provider", "gateway")),
        response=json.dumps(result, ensure_ascii=False, default=str),
    )

    if ok:
        return JsonResponse({"ok": True, "message": "Test SMS sent successfully!", "log_id": log.id})
    else:
        # Auto-refund upon failure
        refund_sms_credits(log, reason="Test dispatch provider failure")
        return JsonResponse({"ok": False, "error": result.get("error", "Dispatch failed (refunded).")}, status=500)
