from __future__ import annotations

from django.conf import settings
from django.db import models


class IntegrationProvider(models.TextChoices):
    WHATSAPP_GATEWAY = "whatsapp_gateway", "WhatsApp Gateway"
    WHATSAPP_META = "whatsapp_meta", "WhatsApp Cloud API (Meta)"
    SMS = "sms", "SMS Gateway"
    EMAIL_SMTP = "email_smtp", "Email SMTP"
    RAZORPAY = "razorpay", "Razorpay"
    STRIPE = "stripe", "Stripe"
    BANK_PAYOUT = "bank_payout", "Bank Payout API"


class IntegrationConnection(models.Model):
    """
    Per-tenant external integration configuration.

    NOTE: Credentials are stored in JSON for now; in production you should store secrets
    in a managed secrets store and keep only reference IDs here.
    """

    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="integration_connections",
    )
    provider = models.CharField(max_length=40, choices=IntegrationProvider.choices, db_index=True)
    name = models.CharField(max_length=120, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)

    credentials = models.JSONField(default=dict, blank=True)
    config = models.JSONField(default=dict, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integration_connections_created",
    )
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["provider", "name", "-created_at"]
        indexes = [models.Index(fields=["company", "provider", "is_active"])]

    def __str__(self) -> str:
        return f"{self.provider}:{self.name or self.id}"


# ==============================================================================
# STEP 58: DYNAMIC APP MARKETPLACE & CONNECTOR CONTRACT MODELS (PHASE 9 & 10)
# ==============================================================================

class MarketplaceCategory(models.TextChoices):
    BANKING = "banking", "Banking & Account Aggregator"
    PAYMENTS = "payments", "Payments & POS"
    ACCOUNTING = "accounting", "Accounting & Statutory"
    COMMERCE = "commerce", "E-Commerce & Storefront"
    COMMUNICATION = "communication", "WhatsApp & Messaging"
    CRM = "crm", "CRM & Lead Automation"
    LOGISTICS = "logistics", "Logistics & Shipping"
    PRODUCTIVITY = "productivity", "Productivity & BI"


class MarketplaceApp(models.Model):
    """
    Catalog of integrations managed dynamically by Company/System Administrators.
    Customers discover and connect these apps from the App Marketplace.
    """
    class AuthMethod(models.TextChoices):
        OAUTH2 = "oauth2", "OAuth 2.0 Authorization"
        API_KEY = "api_key", "API Key / Token"
        WEBHOOK_ONLY = "webhook_only", "Incoming Webhook"
        BASIC_AUTH = "basic_auth", "Basic Auth"
        CONSENT_AA = "consent_aa", "Account Aggregator Consent"

    app_id = models.CharField(max_length=64, unique=True, help_text="Unique identifier e.g. hdfc_corporate, razorpay_pos, shopify_sync")
    name = models.CharField(max_length=120)
    tagline = models.CharField(max_length=255, blank=True, default="")
    description = models.TextField()
    category = models.CharField(max_length=30, choices=MarketplaceCategory.choices, default=MarketplaceCategory.BANKING, db_index=True)
    provider_name = models.CharField(max_length=100)
    icon_url = models.CharField(max_length=255, blank=True, default="")
    icon_class = models.CharField(max_length=50, default="bi-puzzle", help_text="Bootstrap icon fallback e.g. bi-bank, bi-credit-card")

    auth_method = models.CharField(max_length=20, choices=AuthMethod.choices, default=AuthMethod.API_KEY)
    required_scopes = models.JSONField(default=list, blank=True, help_text="List of requested permission scopes")
    supported_plans = models.JSONField(default=list, blank=True, help_text="Available plans e.g. ['free', 'starter', 'pro', 'enterprise']")
    is_free = models.BooleanField(default=True)
    pricing_display = models.CharField(max_length=50, default="Free Included")

    version = models.CharField(max_length=20, default="1.0.0")
    documentation_url = models.CharField(max_length=255, blank=True, default="")
    support_email = models.CharField(max_length=100, blank=True, default="support@billentra.com")

    # Connector Adapter binding (secure trusted python adapter path, NOT arbitrary user code)
    connector_adapter_class = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Path to trusted Python adapter class e.g. api_integrations.connectors.banking.HDFCBankConnector"
    )

    is_published = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_featured", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.app_id}) [{self.category}]"


class CustomerAppInstallation(models.Model):
    """
    Represents an authorized customer/tenant installation of a Marketplace App.
    """
    class Status(models.TextChoices):
        CONNECTED = "connected", "Connected & Active"
        PAUSED = "paused", "Paused by Customer"
        DISCONNECTED = "disconnected", "Disconnected / Revoked"
        ERROR = "error", "Configuration / Token Error"

    app = models.ForeignKey(MarketplaceApp, on_delete=models.CASCADE, related_name="installations")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="installed_apps", db_index=True)
    company = models.ForeignKey("core_settings.CompanySettings", on_delete=models.CASCADE, null=True, blank=True, related_name="installed_apps")
    branch = models.ForeignKey("platform_identity.Branch", on_delete=models.SET_NULL, null=True, blank=True, related_name="installed_apps")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONNECTED, db_index=True)
    credentials_encrypted = models.JSONField(default=dict, blank=True)
    config = models.JSONField(default=dict, blank=True)

    installed_at = models.DateTimeField(auto_now_add=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-installed_at"]
        constraints = [
            models.UniqueConstraint(fields=["app", "owner"], name="uniq_app_owner_installation"),
        ]

    def __str__(self) -> str:
        return f"{self.owner.username} -> {self.app.name} [{self.status}]"

