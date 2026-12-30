import uuid
import secrets
from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.platform.identity.models import TimestampedModel


class PaymentGatewayProvider(TimestampedModel):
    """
    Platform Admin Global Gateway Registry.
    Controls supported providers, display names, signup URLs, documentation,
    credential schemas, country/currency availability, and maintenance states.
    Allows Platform Admin to update signup URLs without deploying code.
    """
    class Category(models.TextChoices):
        AGGREGATOR = "aggregator", "Payment Aggregator"
        BANK_GATEWAY = "bank_gateway", "Direct Bank Gateway"
        UPI_ONLY = "upi_only", "UPI Focused Gateway"
        WALLET_NETWORK = "wallet_network", "Wallet & Network"
        INTERNATIONAL = "international", "Global Multi-Currency"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider_code = models.CharField(max_length=40, unique=True, db_index=True, help_text="e.g. razorpay, phonepe, paytm, payu, cashfree, stripe")
    display_name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    logo_icon = models.CharField(max_length=60, default="bi-credit-card", help_text="Bootstrap icon class or logo URL")
    provider_category = models.CharField(max_length=30, choices=Category.choices, default=Category.AGGREGATOR)
    
    # Official verified links
    official_website = models.URLField(max_length=300, blank=True, default="")
    signup_url = models.URLField(max_length=300, help_text="Official provider onboarding URL")
    developer_documentation_url = models.URLField(max_length=300, blank=True, default="")
    support_url = models.URLField(max_length=300, blank=True, default="")

    # Country & Currency Mappings
    supported_countries = models.JSONField(default=list, blank=True, help_text="List of ISO 3166-1 alpha-2 codes (e.g. ['IN', 'US', 'GB'])")
    supported_currencies = models.JSONField(default=list, blank=True, help_text="List of ISO 4217 currency codes (e.g. ['INR', 'USD', 'EUR'])")
    supported_payment_methods = models.JSONField(default=list, blank=True, help_text="List of methods: ['upi', 'card', 'netbanking', 'wallet', 'qr']")
    supported_environments = models.JSONField(default=list, blank=True, help_text="['test', 'live']")

    # Dynamic Credential Schema (JSON defining fields needed by provider)
    credential_schema = models.JSONField(default=dict, blank=True, help_text="Field definitions and labels required for connection")

    # Display & Operational Controls
    display_priority = models.IntegerField(default=10, db_index=True)
    is_enabled = models.BooleanField(default=True, db_index=True)
    is_maintenance_mode = models.BooleanField(default=False)
    maintenance_message = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "payment_gateway_providers"
        ordering = ("display_priority", "display_name")

    def __str__(self):
        return f"{self.display_name} ({self.provider_code}) [enabled={self.is_enabled}]"


class TenantPaymentGatewayConfig(TimestampedModel):
    """
    Independent multi-tenant payment gateway configuration.
    Each registered business user (Tenant) can connect their own accounts
    for Razorpay, PhonePe, Paytm, PayU, and Cashfree.
    """
    class Provider(models.TextChoices):
        RAZORPAY = "razorpay", "Razorpay"
        PHONEPE = "phonepe", "PhonePe"
        PAYTM = "paytm", "Paytm"
        PAYU = "payu", "PayU"
        CASHFREE = "cashfree", "Cashfree"

    class Environment(models.TextChoices):
        TEST = "test", "Test / Sandbox"
        LIVE = "live", "Live / Production"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "platform_identity.Tenant",
        on_delete=models.CASCADE,
        related_name="payment_gateways",
        help_text="Tenant enterprise that owns this gateway account."
    )
    provider = models.CharField(max_length=32, choices=Provider.choices, db_index=True)
    environment = models.CharField(max_length=16, choices=Environment.choices, db_index=True)

    # Credential validity state for this specific environment row
    is_active = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this environment's credentials are configured and active."
    )

    # Active environment selector (configured on tenant-provider level)
    is_live_selected = models.BooleanField(
        default=False,
        help_text="If True, routes to LIVE environment. If False, routes to TEST environment."
    )

    # Authenticated encrypted JSON token containing API keys, secrets, salt keys
    encrypted_credentials = models.TextField(
        blank=True,
        default="",
        help_text="Fernet authenticated encrypted JSON of API credentials."
    )

    # Masked representation for dashboard UI display
    key_display = models.CharField(
        max_length=96,
        blank=True,
        default="",
        help_text="Masked key, e.g. rzp_test_••••1234"
    )

    # Cryptographically secure random token identifying this tenant & provider webhook
    webhook_token = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text="Opaque unguessable token for receiving inbound webhooks."
    )

    # Audit & Status
    last_tested_at = models.DateTimeField(null=True, blank=True)
    last_test_status = models.CharField(max_length=20, default="untested")
    last_error_message = models.TextField(blank=True, default="")

    class Meta:
        db_table = "tenant_payment_gateway_configs"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "provider", "environment"],
                name="unique_tenant_provider_environment"
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "provider", "environment", "is_active"]),
            models.Index(fields=["webhook_token"]),
        ]

    def save(self, *args, **kwargs):
        if not self.webhook_token:
            self.webhook_token = secrets.token_hex(24)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.tenant_id} | {self.provider} ({self.environment}) [active={self.is_active}]"


class PaymentWebhookEventLog(TimestampedModel):
    """
    Immutable audit ledger for inbound payment gateway webhook events.
    Preserves audit history via SET_NULL if a gateway configuration is removed.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    gateway_config = models.ForeignKey(
        TenantPaymentGatewayConfig,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="webhook_logs",
        help_text="Gateway config that received the webhook. Preserved if config is removed."
    )
    tenant = models.ForeignKey(
        "platform_identity.Tenant",
        on_delete=models.CASCADE,
        related_name="payment_webhook_logs",
        help_text="Tenant that received this webhook event."
    )
    provider = models.CharField(max_length=32, db_index=True)
    event_id = models.CharField(max_length=128, db_index=True)
    payload_hash = models.CharField(max_length=64, blank=True, default="")
    processed = models.BooleanField(default=False)
    response_code = models.IntegerField(default=200)

    class Meta:
        db_table = "payment_webhook_event_logs"
        constraints = [
            models.UniqueConstraint(
                fields=["gateway_config", "event_id"],
                name="unique_gateway_event"
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "provider", "processed"]),
        ]

    def __str__(self):
        return f"WebhookEvent({self.provider}:{self.event_id}) -> Tenant {self.tenant_id}"


class PaymentTransaction(models.Model):
    class Mode(models.TextChoices):
        CASH = "cash", "Cash"
        UPI = "upi", "UPI"
        CARD = "card", "Card"
        WALLET = "wallet", "Wallet"
        RAZORPAY = "razorpay", "Razorpay"
        PHONEPE = "phonepe", "PhonePe"
        PAYTM = "paytm", "Paytm"
        PAYU = "payu", "PayU"
        CASHFREE = "cashfree", "Cashfree"

    class Status(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        REFUNDED = "refunded", "Refunded"

    order = models.ForeignKey("orders.Order", on_delete=models.SET_NULL, null=True, blank=True, related_name="payments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="payments")
    mode = models.CharField(max_length=20, choices=Mode.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    external_ref = models.CharField(max_length=100, blank=True)
    # These fields are deliberately separate from the diagnostic payload. They
    # are the immutable reconciliation keys used by browser callbacks and
    # provider webhooks; secrets and raw provider payloads never belong here.
    invoice = models.ForeignKey(
        "commerce.Invoice", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="payment_transactions",
    )
    provider = models.CharField(max_length=30, blank=True, db_index=True)
    currency = models.CharField(max_length=3, default="INR")
    gateway_order_id = models.CharField(max_length=128, blank=True, db_index=True)
    provider_payment_id = models.CharField(max_length=128, blank=True, db_index=True)
    provider_event_id = models.CharField(max_length=128, blank=True, db_index=True)
    idempotency_key = models.CharField(max_length=96, null=True, blank=True, unique=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Dynamic Multi-Tenant Gateway Reference & Audit
    gateway_config = models.ForeignKey(
        TenantPaymentGatewayConfig,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
        help_text="Tenant gateway configuration used. Preserved via SET_NULL on gateway removal."
    )
    environment = models.CharField(
        max_length=16,
        choices=[("test", "Test"), ("live", "Live")],
        null=True,
        blank=True,
        db_index=True,
        help_text="Records whether transaction was processed in TEST or LIVE mode."
    )


class DailyCashSummary(models.Model):
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cash_summaries")
    business_date = models.DateField()
    opening_cash = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cash_in = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cash_out = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    closing_cash = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        unique_together = ("cashier", "business_date")
