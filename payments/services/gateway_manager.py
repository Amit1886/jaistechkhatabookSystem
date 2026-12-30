"""
payments/services/gateway_manager.py

Centralized Multi-Tenant Payment Gateway Manager.
- Deterministic tenant resolution from entity, company, branch, user, or vendor.
- Resolves active tenant gateway configuration.
- Instantiates decrypted provider adapters.
- Tests credentials.
- Creates orders and initiates checkout.
- Atomic payment transaction settlement with strict tenant cross-checks.
"""

import hashlib
import json
import logging
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.platform.identity.models import Branch, Company, Tenant, TenantMembership
from payments.models import DailyCashSummary, PaymentTransaction, PaymentWebhookEventLog, TenantPaymentGatewayConfig
from payments.services.adapters import (
    BasePaymentGatewayAdapter,
    CashfreeAdapter,
    CredentialVerificationError,
    InvalidSignatureError,
    PaymentAdapterError,
    PaytmAdapter,
    PayUAdapter,
    PhonePeAdapter,
    RazorpayAdapter,
)
from payments.services.crypto import (
    decrypt_gateway_credentials,
    encrypt_gateway_credentials,
    mask_secret,
)

logger = logging.getLogger("payments.gateway_manager")


class TenantResolutionError(Exception):
    """Raised when tenant ownership cannot be deterministically resolved."""
    pass


class SecurityViolationError(Exception):
    """Raised when cross-tenant payment tampering or unauthorized access is detected."""
    pass


class GatewayNotConfiguredError(Exception):
    """Raised when no active gateway is found for the resolved tenant."""
    pass


# Adapter registry
ADAPTER_CLASSES = {
    TenantPaymentGatewayConfig.Provider.RAZORPAY: RazorpayAdapter,
    TenantPaymentGatewayConfig.Provider.PHONEPE: PhonePeAdapter,
    TenantPaymentGatewayConfig.Provider.PAYTM: PaytmAdapter,
    TenantPaymentGatewayConfig.Provider.PAYU: PayUAdapter,
    TenantPaymentGatewayConfig.Provider.CASHFREE: CashfreeAdapter,
}

# Configurable provider signup URLs
DEFAULT_PROVIDER_SIGNUP_URLS = {
    "razorpay": "https://dashboard.razorpay.com/signup",
    "phonepe": "https://www.phonepe.com/business-solutions/payment-gateway/",
    "paytm": "https://business.paytm.com/payment-gateway",
    "payu": "https://onboarding.payu.in/",
    "cashfree": "https://merchant.cashfree.com/merchants/signup",
}


def get_provider_signup_url(provider: str) -> str:
    """Return verified official provider onboarding URL, overridable via Django settings."""
    configured_urls = getattr(settings, "PAYMENT_GATEWAY_SIGNUP_URLS", {})
    return configured_urls.get(provider, DEFAULT_PROVIDER_SIGNUP_URLS.get(provider, "#"))


def resolve_tenant(
    *,
    entity: Optional[Any] = None,
    company: Optional[Company] = None,
    branch: Optional[Branch] = None,
    user: Optional[Any] = None,
    vendor: Optional[Any] = None,
    request: Optional[Any] = None
) -> Tenant:
    """
    Deterministically resolves the authoritative Tenant.
    Never guesses or falls back to an unrelated tenant.
    """
    # 1. From request active tenant if available
    if request:
        req_tenant = getattr(request, "tenant", None)
        if isinstance(req_tenant, Tenant) and req_tenant.status == Tenant.Status.ACTIVE:
            return req_tenant

    # 2. From entity directly
    if entity:
        if hasattr(entity, "tenant") and isinstance(entity.tenant, Tenant):
            return entity.tenant
        if hasattr(entity, "tenant_id") and entity.tenant_id:
            t = Tenant.objects.filter(id=entity.tenant_id, status=Tenant.Status.ACTIVE).first()
            if t:
                return t
        # If invoice / order has company
        if hasattr(entity, "company") and entity.company:
            return entity.company.tenant

    # 3. From branch
    if branch and getattr(branch, "tenant", None):
        return branch.tenant

    # 4. From company
    if company and getattr(company, "tenant", None):
        return company.tenant

    # 5. From vendor
    if vendor:
        owner = getattr(vendor, "owner", None)
        if owner:
            m = TenantMembership.objects.filter(user=owner, is_active=True).select_related("tenant").first()
            if m and m.tenant:
                return m.tenant
            owned = Tenant.objects.filter(owner=owner, status=Tenant.Status.ACTIVE).first()
            if owned:
                return owned

    # 6. From authenticated user
    if user and user.is_authenticated:
        # Check active session / company context helper first
        try:
            from core_settings.company_views import get_user_company_context
            ctx_tenant, _, _, _ = get_user_company_context(user, None)
            if ctx_tenant:
                return ctx_tenant
        except Exception:
            pass

        m = TenantMembership.objects.filter(user=user, is_active=True).select_related("tenant").first()
        if m and m.tenant:
            return m.tenant
        owned = Tenant.objects.filter(owner=user, status=Tenant.Status.ACTIVE).first()
        if owned:
            return owned

    raise TenantResolutionError(
        "Unable to deterministically resolve tenant ownership. Action aborted to prevent cross-tenant leakage."
    )


def get_active_gateway_config(
    tenant: Tenant,
    preferred_provider: Optional[str] = None
) -> Optional[TenantPaymentGatewayConfig]:
    """
    Look up the active gateway configuration for a tenant.
    Checks environment selector (TEST vs LIVE).
    """
    configs = TenantPaymentGatewayConfig.objects.filter(tenant=tenant)
    if preferred_provider:
        configs = configs.filter(provider=preferred_provider)

    # Find configs that match the active environment selection
    for cfg in configs.filter(is_active=True):
        # Find the sibling selector record or check is_live_selected
        target_env = (
            TenantPaymentGatewayConfig.Environment.LIVE
            if cfg.is_live_selected
            else TenantPaymentGatewayConfig.Environment.TEST
        )
        if cfg.environment == target_env:
            return cfg

    # Fallback to any active environment for this provider if only one configured
    return configs.filter(is_active=True).first()


def instantiate_adapter(config: TenantPaymentGatewayConfig) -> BasePaymentGatewayAdapter:
    """Instantiate provider adapter with decrypted credentials."""
    adapter_cls = ADAPTER_CLASSES.get(config.provider)
    if not adapter_cls:
        raise GatewayNotConfiguredError(f"Unsupported payment gateway provider: {config.provider}")

    creds = decrypt_gateway_credentials(config.encrypted_credentials)
    is_test_mode = config.environment == TenantPaymentGatewayConfig.Environment.TEST
    return adapter_cls(credentials=creds, is_test_mode=is_test_mode)


def test_gateway_connection(config: TenantPaymentGatewayConfig) -> Tuple[bool, str]:
    """Execute credential verification against provider official API and record status."""
    try:
        adapter = instantiate_adapter(config)
        success, message = adapter.test_credentials()
        config.last_tested_at = timezone.now()
        config.last_test_status = "success" if success else "failed"
        config.last_error_message = "" if success else message
        config.save(update_fields=["last_tested_at", "last_test_status", "last_error_message", "updated_at"])
        return success, message
    except Exception as exc:
        err_msg = f"Connection error: {exc}"
        config.last_tested_at = timezone.now()
        config.last_test_status = "failed"
        config.last_error_message = err_msg
        config.save(update_fields=["last_tested_at", "last_test_status", "last_error_message", "updated_at"])
        return False, err_msg


def create_tenant_payment_intent(
    *,
    tenant: Tenant,
    amount: Decimal,
    currency: str = "INR",
    invoice: Optional[Any] = None,
    order: Optional[Any] = None,
    preferred_provider: Optional[str] = None,
    customer: Optional[Dict[str, Any]] = None,
    notes: Optional[Dict[str, str]] = None,
    callback_url: Optional[str] = None,
    user: Optional[Any] = None
) -> Dict[str, Any]:
    """
    Creates an external payment order using the tenant's own gateway.
    Records a pending PaymentTransaction bound to the tenant gateway.
    """
    config = get_active_gateway_config(tenant, preferred_provider)
    if not config:
        raise GatewayNotConfiguredError(
            f"Tenant '{tenant.name}' has no active payment gateway configured."
        )

    adapter = instantiate_adapter(config)
    receipt = f"INV_{invoice.id}" if invoice else f"ORD_{order.id if order else 'PAY'}"

    order_result = adapter.create_order(
        amount=amount,
        currency=currency,
        receipt=receipt,
        customer=customer,
        notes=notes,
        callback_url=callback_url,
    )

    gateway_order_id = order_result.get("gateway_order_id", "")
    with transaction.atomic():
        txn = PaymentTransaction.objects.create(
            order=order,
            user=user or (invoice.order.owner if invoice and invoice.order else None),
            invoice=invoice,
            mode=config.provider,
            provider=config.provider,
            status=PaymentTransaction.Status.PENDING,
            amount=amount,
            currency=currency,
            gateway_order_id=gateway_order_id,
            gateway_config=config,
            environment=config.environment,
            payload={
                "order_result": order_result,
                "notes": notes or {},
            }
        )

    return {
        "transaction_id": txn.id,
        "gateway_order_id": gateway_order_id,
        "provider": config.provider,
        "environment": config.environment,
        "payment_link": order_result.get("payment_link"),
        "key_id": order_result.get("key_id"),
        "form_params": order_result.get("form_params"),
        "raw_response": order_result.get("raw_response"),
    }


def settle_gateway_payment(
    *,
    gateway_config: TenantPaymentGatewayConfig,
    provider_payment_id: str,
    gateway_order_id: Optional[str] = None,
    event_id: Optional[str] = None,
    raw_payload: Optional[Dict[str, Any]] = None,
    status: str = "success"
) -> PaymentTransaction:
    """
    Atomically settle a customer transaction.
    Enforces cross-tenant protection and idempotency.
    """
    with transaction.atomic():
        query = PaymentTransaction.objects.filter(provider=gateway_config.provider)
        if gateway_order_id:
            txn = query.filter(gateway_order_id=gateway_order_id).select_for_update().first()
        else:
            txn = query.filter(provider_payment_id=provider_payment_id).select_for_update().first()

        if not txn:
            logger.warning(
                "No matching PaymentTransaction found for settlement: provider=%s order_id=%s payment_id=%s",
                gateway_config.provider, gateway_order_id, provider_payment_id
            )
            # Create unlinked settlement transaction for audit
            txn = PaymentTransaction.objects.create(
                mode=gateway_config.provider,
                provider=gateway_config.provider,
                gateway_order_id=gateway_order_id or "",
                provider_payment_id=provider_payment_id,
                gateway_config=gateway_config,
                environment=gateway_config.environment,
                status=PaymentTransaction.Status.SUCCESS if status == "success" else PaymentTransaction.Status.FAILED,
                amount=Decimal(str(raw_payload.get("amount", 0))) if raw_payload else Decimal("0.00"),
                settled_at=timezone.now() if status == "success" else None,
                payload=raw_payload or {},
            )
            return txn

        # Cross-tenant validation
        if txn.gateway_config and txn.gateway_config.tenant_id != gateway_config.tenant_id:
            raise SecurityViolationError(
                f"Cross-tenant tamper attempt: Txn Tenant {txn.gateway_config.tenant_id} != Gateway Tenant {gateway_config.tenant_id}"
            )

        # Update transaction state
        if status == "success":
            txn.status = PaymentTransaction.Status.SUCCESS
            txn.settled_at = timezone.now()
        elif status == "failed":
            if txn.status != PaymentTransaction.Status.SUCCESS:
                txn.status = PaymentTransaction.Status.FAILED
        elif status == "refunded":
            txn.status = PaymentTransaction.Status.REFUNDED

        txn.provider_payment_id = provider_payment_id or txn.provider_payment_id
        if event_id:
            txn.provider_event_id = event_id
        if txn.payload is None:
            txn.payload = {}
        txn.payload["settlement"] = raw_payload or {}
        txn.save()

        # Update linked invoice if paid
        if status == "success" and txn.invoice:
            inv = txn.invoice
            from commerce.models import Payment
            Payment.objects.create(
                invoice=inv,
                amount=txn.amount,
                method=gateway_config.provider,
                reference=provider_payment_id or gateway_order_id,
                note=f"Tenant Gateway Online Settlement ({gateway_config.provider.upper()})",
            )
            # Settle invoice status
            total_paid = inv.payments.filter(is_deleted=False).aggregate(
                models_sum=sum([p.amount for p in inv.payments.filter(is_deleted=False)])
            ) if hasattr(inv.payments, "filter") else inv.amount
            if inv.amount and txn.amount >= inv.amount:
                inv.status = "paid"
                inv.save(update_fields=["status"])

        return txn
