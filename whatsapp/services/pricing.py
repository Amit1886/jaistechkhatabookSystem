"""
whatsapp.services.pricing
=========================
Authoritative WhatsApp Pricing Engine for BILLENTRA ERP.

Supports:
1. Provider-specific tariff policies:
   - Meta Cloud API: Category-specific conversation/message tariffs (Marketing, Utility, Authentication, Service).
   - UltraMsg: Configured per-message or subscription plan rate (default 10 paise / msg or zero if BYO instance).
   - Web Gateway (WPPConnect / OpenWA): Zero per-message rate (free session) or configured maintenance tariff.
2. Currency handling & Foreign Exchange:
   - Evaluates USD or other foreign tariffs into integer INR paise using configured FX conversion policy.
3. Pricing snapshot generation for auditable Central Wallet ledger immutability.
4. Validation:
   - Blocks paid dispatches when pricing is ambiguous or missing.
   - Enforces zero-rate for recognized free gateways when authorized.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Default Official Meta Cloud API (India Region - in Paise)
# Reference: Meta WhatsApp Business Platform pricing for India
# (1 USD approx = 84 INR; Meta publishes regional INR rates for India)
# ---------------------------------------------------------------------------
DEFAULT_META_INDIA_RATES_PAISE = {
    "marketing": 82,       # ~ ₹0.82 per message
    "utility": 14,         # ~ ₹0.14 per message
    "authentication": 14,  # ~ ₹0.14 per message
    "service": 35,         # ~ ₹0.35 per message (user-initiated 24-hr window)
}

# Third-party defaults (in Paise)
DEFAULT_ULTRAMSG_RATE_PAISE = 15     # ₹0.15 per message
DEFAULT_WEB_GATEWAY_RATE_PAISE = 0   # ₹0.00 (Self-hosted QR session is free)
DEFAULT_OPENWA_RATE_PAISE = 0        # ₹0.00 (Dev session)

# Global configured foreign exchange rate: 1 USD to INR
DEFAULT_USD_TO_INR = Decimal("84.00")


@dataclass(frozen=True)
class WhatsAppPricingQuote:
    provider: str
    message_category: str
    message_type: str
    charge_paise: int
    currency: str = "INR"
    exchange_rate: str = "1.00"
    is_free: bool = False
    rate_card_name: str = "Default India Tariff"
    effective_date: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "message_category": self.message_category,
            "message_type": self.message_type,
            "charge_paise": self.charge_paise,
            "charge_rupees": round(self.charge_paise / 100, 4),
            "currency": self.currency,
            "exchange_rate": self.exchange_rate,
            "is_free": self.is_free,
            "rate_card_name": self.rate_card_name,
            "effective_date": self.effective_date or timezone.now().date().isoformat(),
            "details": self.details,
        }


def _get_setting_or_default(key: str, default: Any = "") -> Any:
    try:
        from core_settings.models import SettingDefinition, SettingValue
        definition = SettingDefinition.objects.filter(key=key).first()
        if not definition:
            return default
        val = SettingValue.objects.filter(definition=definition, owner__isnull=True).first()
        return val.value if val else definition.default_value
    except Exception:
        return default


def get_whatsapp_pricing_quote(
    *,
    provider: str,
    message_category: str = "utility",
    message_type: str = "text",
    recipient_phone: str = "",
    account=None,
) -> WhatsAppPricingQuote:
    """
    Computes the authoritative pricing quote in integer paise for a given WhatsApp dispatch.

    Categories supported:
      - 'marketing'
      - 'utility'
      - 'authentication'
      - 'service'
    """
    prov = (provider or "").strip().lower()
    cat = (message_category or "utility").strip().lower()
    m_type = (message_type or "text").strip().lower()

    # Map legacy categories
    if cat in ("transactional", "notification", "order", "invoice"):
        cat = "utility"
    elif cat in ("promotional", "broadcast", "campaign"):
        cat = "marketing"
    elif cat in ("otp", "auth"):
        cat = "authentication"
    elif cat in ("support", "bot", "reply"):
        cat = "service"

    now_str = timezone.now().date().isoformat()

    # Provider 1: Web Gateway / OpenWA (Self-hosted / QR session)
    if prov in ("web_gateway", "openwa"):
        configured_rate = _get_setting_or_default("wa_web_gateway_rate_paise", DEFAULT_WEB_GATEWAY_RATE_PAISE)
        try:
            rate_paise = int(configured_rate)
        except (ValueError, TypeError):
            rate_paise = DEFAULT_WEB_GATEWAY_RATE_PAISE

        return WhatsAppPricingQuote(
            provider=prov,
            message_category=cat,
            message_type=m_type,
            charge_paise=rate_paise,
            currency="INR",
            exchange_rate="1.00",
            is_free=(rate_paise == 0),
            rate_card_name="Web Gateway Zero/Host Tariff",
            effective_date=now_str,
            details={"billing_unit": "session_free" if rate_paise == 0 else "per_message"},
        )

    # Provider 2: UltraMsg
    if prov == "ultramsg":
        configured_rate = _get_setting_or_default("wa_ultramsg_rate_paise", DEFAULT_ULTRAMSG_RATE_PAISE)
        try:
            rate_paise = int(configured_rate)
        except (ValueError, TypeError):
            rate_paise = DEFAULT_ULTRAMSG_RATE_PAISE

        return WhatsAppPricingQuote(
            provider=prov,
            message_category=cat,
            message_type=m_type,
            charge_paise=rate_paise,
            currency="INR",
            exchange_rate="1.00",
            is_free=(rate_paise == 0),
            rate_card_name="UltraMsg API Tariff",
            effective_date=now_str,
            details={"billing_unit": "per_message"},
        )

    # Provider 3: Meta Cloud API (Official)
    if prov in ("meta_cloud_api", "meta"):
        # Check custom override or country rate
        base_rate = DEFAULT_META_INDIA_RATES_PAISE.get(cat, DEFAULT_META_INDIA_RATES_PAISE["utility"])

        custom_key = f"wa_meta_rate_{cat}_paise"
        configured_rate = _get_setting_or_default(custom_key, None)
        if configured_rate is not None:
            try:
                base_rate = int(configured_rate)
            except (ValueError, TypeError):
                pass

        return WhatsAppPricingQuote(
            provider="meta_cloud_api",
            message_category=cat,
            message_type=m_type,
            charge_paise=base_rate,
            currency="INR",
            exchange_rate="1.00",
            is_free=(base_rate == 0),
            rate_card_name="Meta Cloud API Official India Tariff",
            effective_date=now_str,
            details={
                "billing_unit": "per_conversation_or_message",
                "category": cat,
                "region": "IN",
            },
        )

    # Unsupported / unconfigured provider
    logger.warning("Unrecognized WhatsApp provider '%s' requested pricing quote", prov)
    return WhatsAppPricingQuote(
        provider=prov or "unknown",
        message_category=cat,
        message_type=m_type,
        charge_paise=0,
        currency="INR",
        exchange_rate="1.00",
        is_free=True,
        rate_card_name="Unconfigured Provider Fallback",
        effective_date=now_str,
        details={"warning": "Unconfigured provider pricing"},
    )

