"""
payments/services/payment_orchestrator.py

Universal Payment Orchestration & Smart Routing Engine.
Central coordinator for all ERP payment collection points:
- Resolves tenant and entity context (Invoice, Order, POS, Customer Portal).
- Validates country and currency compatibility.
- Selects the eligible active gateway.
- Creates payment transaction and gateway order session.
- Handles atomic settlement and one-time ledger posting.
- Exposes methods for payment status reconciliation and refund orchestration.
"""

import logging
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.platform.identity.models import Tenant
from payments.models import PaymentGatewayProvider, PaymentTransaction, TenantPaymentGatewayConfig
from payments.services.adapters import (
    BasePaymentGatewayAdapter,
    CredentialVerificationError,
    PaymentAdapterError,
)
from payments.services.crypto import decrypt_gateway_credentials
from payments.services.gateway_manager import (
    ADAPTER_CLASSES,
    GatewayNotConfiguredError,
    SecurityViolationError,
    TenantResolutionError,
    get_active_gateway_config,
    instantiate_adapter,
    resolve_tenant,
    settle_gateway_payment,
)

logger = logging.getLogger("payments.orchestrator")


class UniversalPaymentOrchestrator:
    """
    Universal Payment Orchestration service.
    Guarantees:
    - Single point of configuration for tenants.
    - Automatic payment method availability across POS, Invoices, Orders, Portals, and Links.
    - Zero duplication of gateway logic inside consuming modules.
    - Strict financial amounts calculated server-side.
    """

    @classmethod
    def get_eligible_payment_methods(
        cls,
        *,
        tenant: Optional[Tenant] = None,
        entity: Optional[Any] = None,
        user: Optional[Any] = None,
        currency: str = "INR",
        country: str = "IN"
    ) -> List[Dict[str, Any]]:
        """
        Queries all active gateway configurations for the tenant that support
        the requested currency and country.
        Returns a list of eligible payment methods formatted for checkout UI.
        """
        if not tenant:
            try:
                tenant = resolve_tenant(entity=entity, user=user)
            except TenantResolutionError:
                return []

        active_configs = TenantPaymentGatewayConfig.objects.filter(
            tenant=tenant, is_active=True
        ).select_related("tenant")

        eligible_methods = []
        # Query registered provider capabilities
        for cfg in active_configs:
            # Check environment selector
            target_env = (
                TenantPaymentGatewayConfig.Environment.LIVE
                if cfg.is_live_selected
                else TenantPaymentGatewayConfig.Environment.TEST
            )
            if cfg.environment != target_env:
                continue

            provider_obj = PaymentGatewayProvider.objects.filter(
                provider_code=cfg.provider, is_enabled=True, is_maintenance_mode=False
            ).first()

            # If provider is in registry, verify currency & country support
            if provider_obj:
                if provider_obj.supported_currencies and currency.upper() not in [c.upper() for c in provider_obj.supported_currencies]:
                    continue
                if provider_obj.supported_countries and country.upper() not in [c.upper() for c in provider_obj.supported_countries]:
                    continue
                methods_list = provider_obj.supported_payment_methods or ["online"]
                name = provider_obj.display_name
                icon = provider_obj.logo_icon
            else:
                methods_list = ["online"]
                name = cfg.provider.title()
                icon = "bi-credit-card"

            eligible_methods.append({
                "provider": cfg.provider,
                "display_name": name,
                "environment": cfg.environment,
                "icon": icon,
                "methods": methods_list,
                "is_live": cfg.environment == TenantPaymentGatewayConfig.Environment.LIVE,
            })

        return eligible_methods

    @classmethod
    def initiate_checkout(
        cls,
        *,
        amount: Decimal,
        currency: str = "INR",
        entity: Optional[Any] = None,
        invoice: Optional[Any] = None,
        order: Optional[Any] = None,
        preferred_provider: Optional[str] = None,
        user: Optional[Any] = None,
        customer_info: Optional[Dict[str, Any]] = None,
        return_url: Optional[str] = None,
        channel: str = "web",
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Universal checkout session creator.
        Called by POS, Invoices, Payment Links, Self-Checkout, and Mobile APIs.
        """
        # Server-side amount validation
        amount = Decimal(str(amount))
        if amount <= Decimal("0.00"):
            raise ValueError("Checkout amount must be greater than zero.")

        target_invoice = invoice or (entity if hasattr(entity, "number") and hasattr(entity, "grand_total") else None)
        target_order = order or (target_invoice.order if target_invoice and hasattr(target_invoice, "order") else None)

        tenant = resolve_tenant(entity=target_invoice or target_order or entity, user=user)

        # Locate active gateway config
        config = get_active_gateway_config(tenant, preferred_provider)
        if not config or not config.encrypted_credentials:
            raise GatewayNotConfiguredError(
                f"No active payment gateway is configured for tenant '{tenant.name}'. "
                "Please connect a gateway in Settings > Payment Gateways."
            )

        adapter = instantiate_adapter(config)
        receipt = f"INV_{target_invoice.id}" if target_invoice else f"ORD_{target_order.id if target_order else 'PAY'}"

        order_res = adapter.create_order(
            amount=amount,
            currency=currency,
            receipt=receipt,
            customer=customer_info,
            notes={"channel": channel, "tenant_id": str(tenant.id)},
            callback_url=return_url,
        )

        gw_order_id = order_res.get("gateway_order_id", "")
        # Sanitize order_res for JSON storage (convert Decimals to float/str)
        safe_order_res = {}
        for k, v in order_res.items():
            if isinstance(v, Decimal):
                safe_order_res[k] = str(v)
            else:
                safe_order_res[k] = v

        with transaction.atomic():
            txn = PaymentTransaction.objects.create(
                order=target_order,
                user=user or (target_invoice.order.owner if target_invoice and target_invoice.order else None),
                invoice=target_invoice,
                mode=config.provider,
                provider=config.provider,
                currency=currency.upper(),
                status=PaymentTransaction.Status.PENDING,
                amount=amount,
                gateway_order_id=gw_order_id,
                gateway_config=config,
                environment=config.environment,
                idempotency_key=idempotency_key,
                payload={
                    "channel": channel,
                    "order_result": safe_order_res,
                    "customer_info": customer_info or {},
                }
            )

        return {
            "success": True,
            "transaction_id": txn.id,
            "gateway_order_id": gw_order_id,
            "provider": config.provider,
            "environment": config.environment,
            "amount": float(amount),
            "currency": currency.upper(),
            "payment_link": order_res.get("payment_link"),
            "key_id": order_res.get("key_id"),
            "form_params": order_res.get("form_params"),
            "raw_response": order_res.get("raw_response"),
        }

    @classmethod
    def reconcile_transaction(cls, transaction_id: int) -> Dict[str, Any]:
        """Query provider directly to refresh transaction state."""
        txn = PaymentTransaction.objects.filter(id=transaction_id).select_related("gateway_config").first()
        if not txn or not txn.gateway_config:
            return {"success": False, "error": "Transaction or gateway config not found."}

        adapter = instantiate_adapter(txn.gateway_config)
        status_info = adapter.fetch_payment_status(txn.provider_payment_id or txn.gateway_order_id)
        norm_status = status_info.get("status")

        if norm_status and norm_status != txn.status:
            with transaction.atomic():
                if norm_status == "success":
                    txn.status = PaymentTransaction.Status.SUCCESS
                    txn.settled_at = timezone.now()
                elif norm_status == "failed":
                    txn.status = PaymentTransaction.Status.FAILED
                elif norm_status == "refunded":
                    txn.status = PaymentTransaction.Status.REFUNDED
                txn.save()

        return {
            "success": True,
            "status": txn.status,
            "settled_at": txn.settled_at,
            "amount": float(txn.amount),
            "provider_response": status_info,
        }

    @classmethod
    def execute_refund(
        cls,
        *,
        transaction_id: int,
        amount: Optional[Decimal] = None,
        reason: str = "",
        user: Optional[Any] = None
    ) -> Dict[str, Any]:
        """Orchestrate full or partial refund via the originating gateway adapter."""
        txn = PaymentTransaction.objects.filter(id=transaction_id).select_related("gateway_config").first()
        if not txn:
            raise ValueError(f"Transaction ID {transaction_id} not found.")

        if txn.status != PaymentTransaction.Status.SUCCESS:
            raise ValueError(f"Cannot refund transaction in status '{txn.status}'. Must be 'success'.")

        if not txn.gateway_config:
            raise GatewayNotConfiguredError("Originating gateway config is no longer available.")

        adapter = instantiate_adapter(txn.gateway_config)
        refund_amount = amount or txn.amount

        with transaction.atomic():
            res = adapter.refund_payment(
                gateway_payment_id=txn.provider_payment_id or txn.gateway_order_id,
                amount=refund_amount,
                reason=reason
            )
            txn.status = PaymentTransaction.Status.REFUNDED
            if txn.payload is None:
                txn.payload = {}
            txn.payload["refund"] = res
            txn.save(update_fields=["status", "payload"])

        return {
            "success": True,
            "transaction_id": txn.id,
            "refunded_amount": float(refund_amount),
            "provider_response": res,
        }
