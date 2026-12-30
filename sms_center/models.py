from decimal import Decimal
from django.conf import settings
from django.db import models


class SMSProviderSettings(models.Model):
    class Provider(models.TextChoices):
        GOOGLE = "google", "Google"
        FAST2SMS = "fast2sms", "Fast2SMS"
        CUSTOM_HTTP = "custom_http", "Custom HTTP Gateway"

    provider = models.CharField(max_length=30, choices=Provider.choices, default=Provider.GOOGLE, unique=True)
    api_key = models.CharField(max_length=255, blank=True)
    sender_id = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_provider_configs_created",
        help_text="Administrator who configured this provider setting",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_provider_configs_updated",
        help_text="Administrator who last updated this provider setting",
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        verbose_name = "SMS Provider Setting"
        verbose_name_plural = "SMS Provider Settings"

    def __str__(self) -> str:
        return f"{self.get_provider_display()} (active={self.is_active})"


class SMSTemplate(models.Model):
    class TemplateType(models.TextChoices):
        ORDER = "order", "Order"
        INVOICE = "invoice", "Invoice"
        VOUCHER = "voucher", "Voucher"
        BILLING = "billing", "Billing"
        OTP = "otp", "OTP Authentication"
        PROMOTIONAL = "promotional", "Promotional Campaign"
        ALERT = "alert", "Security & System Alert"

    title = models.CharField(max_length=200)
    template_type = models.CharField(max_length=20, choices=TemplateType.choices, db_index=True)
    message_text = models.TextField(
        help_text="Supports variables: {{name}}, {{amount}}, {{invoice_no}}, {{date}}, {{company}}"
    )
    image_url = models.URLField(blank=True, null=True)
    enabled = models.BooleanField(default=True, db_index=True)
    dlt_template_id = models.CharField(max_length=64, blank=True, default="", help_text="DLT registered template ID if required")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_templates_created",
        help_text="User/Admin who created this template",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_templates_updated",
        help_text="User/Admin who last updated this template",
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        ordering = ["template_type", "title"]

    def __str__(self) -> str:
        return f"{self.title} ({self.template_type})"


class SMSWallet(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sms_wallet",
    )
    balance_credits = models.PositiveIntegerField(
        default=0,
        help_text="Authoritative available SMS message credits",
    )
    total_purchased_credits = models.PositiveIntegerField(default=0)
    total_consumed_credits = models.PositiveIntegerField(default=0)
    total_failed_refunded_credits = models.PositiveIntegerField(default=0)
    currency = models.CharField(max_length=10, default="INR")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "SMS Credit Wallet"
        verbose_name_plural = "SMS Credit Wallets"

    def __str__(self) -> str:
        return f"Wallet({self.user.username}): {self.balance_credits} credits"


class SMSWalletTransaction(models.Model):
    class TxType(models.TextChoices):
        RECHARGE = "recharge", "Credit Purchase / Recharge"
        CONSUMPTION = "consumption", "SMS Dispatch Consumption"
        REFUND = "refund", "Delivery Failure Refund"
        ADMIN_ADJUSTMENT = "admin_adj", "Manual Admin Adjustment"
        BONUS = "bonus", "Promotional / Welcome Bonus"

    wallet = models.ForeignKey(
        SMSWallet,
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    tx_type = models.CharField(max_length=20, choices=TxType.choices, db_index=True)
    credits = models.IntegerField(
        help_text="Positive for recharge/refund, negative for consumption",
    )
    balance_after = models.PositiveIntegerField(help_text="Wallet credit balance after transaction applied")
    reference = models.CharField(max_length=120, blank=True, db_index=True)
    idempotency_key = models.CharField(max_length=96, unique=True, db_index=True, blank=True, null=True)
    description = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_wallet_txns_initiated",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.wallet.user.username} | {self.tx_type} | {self.credits} credits"


class SMSCreditPackage(models.Model):
    name = models.CharField(max_length=100)
    credits = models.PositiveIntegerField(help_text="Number of SMS credits included")
    base_price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Base price in INR")
    tax_rate_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("18.00"), help_text="GST percentage")
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "credits"]

    def __str__(self) -> str:
        return f"{self.name} - {self.credits} Credits (₹{self.total_price})"

    @property
    def tax_amount(self) -> Decimal:
        return (self.base_price * (self.tax_rate_percent / Decimal("100.00"))).quantize(Decimal("0.01"))

    @property
    def total_price(self) -> Decimal:
        return (self.base_price + self.tax_amount).quantize(Decimal("0.01"))

    @property
    def rate_per_sms(self) -> Decimal:
        if self.credits > 0:
            return (self.base_price / Decimal(self.credits)).quantize(Decimal("0.0001"))
        return Decimal("0.00")


class SMSRechargeOrder(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending Payment"
        SUCCESS = "success", "Payment Settled & Credited"
        FAILED = "failed", "Payment Failed"
        CANCELLED = "cancelled", "Cancelled"

    order_number = models.CharField(max_length=64, unique=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sms_recharge_orders",
    )
    package = models.ForeignKey(
        SMSCreditPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recharge_orders",
    )
    credits = models.PositiveIntegerField()
    base_amount = models.DecimalField(max_digits=10, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default="INR")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    payment_gateway = models.CharField(max_length=40, default="razorpay")
    gateway_order_id = models.CharField(max_length=128, blank=True, db_index=True)
    gateway_payment_id = models.CharField(max_length=128, blank=True, db_index=True)
    idempotency_key = models.CharField(max_length=96, unique=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.order_number} | {self.user.username} | {self.credits} cr | {self.status}"


class SMSLog(models.Model):
    class Status(models.TextChoices):
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"
        PENDING = "pending", "Pending Dispatch"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_logs",
        help_text="Tenant / business user who initiated or owns this SMS dispatch",
    )
    mobile = models.CharField(max_length=30, db_index=True)
    message = models.TextField()
    template = models.ForeignKey(SMSTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name="logs")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SENT, db_index=True)
    response = models.TextField(blank=True)
    provider = models.CharField(max_length=40, blank=True, default="", help_text="Gateway provider used for dispatch")
    credits_deducted = models.PositiveIntegerField(default=1, help_text="Number of message segment credits billed")
    wallet_transaction = models.ForeignKey(
        "wallet.WalletTransaction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sms_logs",
        help_text="Associated Central Wallet transaction entry",
    )
    idempotency_key = models.CharField(max_length=96, blank=True, default="", db_index=True)
    refund_status = models.CharField(max_length=20, blank=True, default="", help_text="refunded if failed SMS was reimbursed")
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self) -> str:
        return f"{self.mobile} [{self.status}] {self.timestamp:%Y-%m-%d %H:%M}"

    @property
    def masked_mobile(self) -> str:
        raw = (self.mobile or "").strip()
        if not raw:
            return "-"
        if len(raw) <= 4:
            return raw
        return raw[:2] + ("*" * (len(raw) - 4)) + raw[-2:]
