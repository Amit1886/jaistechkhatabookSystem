"""
payments/services/vendor_bridge.py

VendorGatewayBridgeService.
Provides backward compatibility for existing code querying VendorPaymentGatewayConfig
(e.g., storefront checkout, digital_card, payments/services/settlement.py).

Guarantees:
- Never writes decrypted credentials into VendorPaymentGatewayConfig.config JSONField.
- Provides an ephemeral runtime adapter for legacy callers.
- Preserves existing Razorpay storefront checkout without breaking API contracts.
"""

import logging
from typing import Any, Dict, Optional

from apps.platform.identity.models import Tenant, TenantMembership
from payments.models import TenantPaymentGatewayConfig
from payments.services.adapters import RazorpayAdapter
from payments.services.crypto import decrypt_gateway_credentials
from vendors.models import Vendor, VendorPaymentGatewayConfig

logger = logging.getLogger("payments.vendor_bridge")


class EphemeralRuntimeGateway:
    """
    Ephemeral in-memory object acting as a drop-in replacement for
    VendorPaymentGatewayConfig in legacy settlement code.
    Contains runtime decrypted credentials without persisting plaintext to disk.
    """
    def __init__(self, tenant_config: TenantPaymentGatewayConfig):
        self.id = tenant_config.id
        self.provider = tenant_config.provider
        self.is_active = tenant_config.is_active
        self.vendor = None
        self.tenant_config = tenant_config
        self.decrypted_config = decrypt_gateway_credentials(tenant_config.encrypted_credentials)

    @property
    def config(self) -> Dict[str, Any]:
        """Provides in-memory config dict for legacy readers."""
        return self.decrypted_config


class VendorGatewayBridgeService:
    """
    Bridge service linking legacy Vendor/VendorPaymentGatewayConfig callers
    to the authoritative TenantPaymentGatewayConfig.
    """

    @classmethod
    def get_runtime_gateway_for_owner(cls, owner: Any, channel: str = "web") -> Optional[EphemeralRuntimeGateway]:
        """
        Legacy settlement resolver drop-in.
        Resolves owner to Tenant, then returns the active Razorpay runtime adapter.
        """
        if not owner:
            return None

        # Resolve owner to Tenant
        membership = TenantMembership.objects.filter(user=owner, is_active=True).select_related("tenant").first()
        tenant = membership.tenant if membership else Tenant.objects.filter(owner=owner, status=Tenant.Status.ACTIVE).first()
        if not tenant:
            # Fallback check on legacy Vendor model
            vendor = Vendor.objects.filter(owner=owner).first()
            if vendor:
                legacy = VendorPaymentGatewayConfig.objects.filter(
                    vendor=vendor, provider="razorpay", is_active=True
                ).first()
                if legacy and legacy.config:
                    # Wrap legacy config into an ephemeral runtime object
                    class LegacyWrapper:
                        def __init__(self, leg):
                            self.id = leg.id
                            self.provider = leg.provider
                            self.is_active = leg.is_active
                            self.vendor = leg.vendor
                            self.config = leg.config or {}
                    return LegacyWrapper(legacy)
            return None

        # Look up active Tenant gateway
        cfg = TenantPaymentGatewayConfig.objects.filter(
            tenant=tenant,
            provider=TenantPaymentGatewayConfig.Provider.RAZORPAY,
            is_active=True
        ).first()

        if not cfg or not cfg.encrypted_credentials:
            return None

        return EphemeralRuntimeGateway(cfg)
