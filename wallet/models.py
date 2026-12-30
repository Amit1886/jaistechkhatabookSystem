from __future__ import annotations

from decimal import Decimal
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Wallet(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    # Legacy DecimalField (Rupees) kept for backward compatibility with existing tests/apps
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    # Authoritative integer paise storage (1 INR = 100 paise) to avoid floating-point math
    balance_paise = models.BigIntegerField(default=0, db_index=True)
    total_credited_paise = models.BigIntegerField(default=0)
    total_debited_paise = models.BigIntegerField(default=0)
    total_refunded_paise = models.BigIntegerField(default=0)
    
    currency = models.CharField(max_length=10, default="INR", db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    low_balance_threshold_paise = models.BigIntegerField(default=10000)  # Default ₹100.00
    
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "currency"]),
        ]

    def sync_legacy_balance(self):
        """Syncs legacy decimal balance from authoritative integer paise."""
        self.balance = Decimal(self.balance_paise) / Decimal(100)

    @property
    def balance_rupees(self) -> Decimal:
        return Decimal(self.balance_paise) / Decimal(100)

    @property
    def is_low_balance(self) -> bool:
        return self.balance_paise <= self.low_balance_threshold_paise

    @property
    def amount_rupees(self) -> Decimal:
        return Decimal(self.amount_paise) / Decimal(100)

    @property
    def balance_after_rupees(self) -> Decimal:
        return Decimal(self.balance_after_paise) / Decimal(100)

    def __str__(self) -> str:
        return f"Wallet(user_id={self.user_id}, balance=₹{self.balance_rupees})"


class WalletTransaction(models.Model):
    class EntryType(models.TextChoices):
        CREDIT = "credit", "Credit"
        DEBIT = "debit", "Debit"
        REFUND = "refund", "Refund"
        ADJUSTMENT = "adjustment", "Adjustment"
        REVERSAL = "reversal", "Reversal"

    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        PENDING = "pending", "Pending"
        FAILED = "failed", "Failed"
        REVERSED = "reversed", "Reversed"

    class ServiceCode(models.TextChoices):
        RECHARGE = "recharge", "Wallet Recharge"
        SMS = "sms", "SMS Service"
        WHATSAPP = "whatsapp", "WhatsApp Service"
        RCS = "rcs", "RCS Messaging"
        SHIPROCKET = "shiprocket", "Shiprocket Logistics"
        AI = "ai", "AI Engine"
        VOICE_AI = "voice_ai", "Voice AI Assistant"
        EMAIL = "email", "Email Service"
        STOREFRONT = "storefront", "Storefront Settlement"
        MANUAL = "manual", "Manual Adjustment"
        SYSTEM = "system", "System General"

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="transactions", db_index=True)
    entry_type = models.CharField(max_length=16, choices=EntryType.choices, db_index=True)
    
    # Legacy DecimalField (Rupees)
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    # Authoritative integer amount in paise
    amount_paise = models.BigIntegerField(default=0, db_index=True)
    
    # Audit trail snapshots
    balance_before_paise = models.BigIntegerField(default=0)
    balance_after_paise = models.BigIntegerField(default=0)
    
    service_code = models.CharField(max_length=32, choices=ServiceCode.choices, default=ServiceCode.SYSTEM, db_index=True)
    service_tx_id = models.CharField(max_length=120, blank=True, default="", db_index=True)
    
    source = models.CharField(max_length=80, default="system", db_index=True)
    reference = models.CharField(max_length=120, blank=True, default="", db_index=True)
    
    # Strict Idempotency guarantee
    idempotency_key = models.CharField(max_length=128, unique=True, null=True, blank=True, db_index=True)
    
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.COMPLETED, db_index=True)
    description = models.CharField(max_length=255, blank=True, default="")
    
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wallet_txs_initiated",
    )
    
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["wallet", "created_at"]),
            models.Index(fields=["wallet", "entry_type", "created_at"]),
            models.Index(fields=["service_code", "service_tx_id"]),
            models.Index(fields=["source"]),
        ]

    @property
    def amount_rupees(self) -> Decimal:
        return Decimal(self.amount_paise) / Decimal(100)

    @property
    def balance_after_rupees(self) -> Decimal:
        return Decimal(self.balance_after_paise) / Decimal(100)

    def __str__(self) -> str:
        return f"Txn #{self.id} [{self.entry_type.upper()}] ₹{Decimal(self.amount_paise)/Decimal(100)} ({self.service_code})"


class WalletRechargeOrder(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        UPI = "upi", "UPI / QR"
        CARD = "card", "Debit / Credit Card"
        NETBANKING = "netbanking", "Net Banking"
        WALLET = "gateway_wallet", "Digital Wallet"
        MOCK = "mock", "Simulation / Test Gateway"

    order_number = models.CharField(max_length=64, unique=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet_recharges", db_index=True)
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="recharge_orders", db_index=True)
    
    # In Paise
    base_amount_paise = models.BigIntegerField()
    tax_amount_paise = models.BigIntegerField(default=0)  # GST 18%
    total_amount_paise = models.BigIntegerField()
    
    currency = models.CharField(max_length=10, default="INR")
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.UPI)
    gateway_provider = models.CharField(max_length=40, default="razorpay")
    gateway_order_id = models.CharField(max_length=120, blank=True, default="", db_index=True)
    gateway_payment_id = models.CharField(max_length=120, blank=True, default="", db_index=True)
    gateway_signature = models.CharField(max_length=255, blank=True, default="")
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["gateway_order_id"]),
            models.Index(fields=["gateway_payment_id"]),
        ]

    @property
    def base_amount_rupees(self) -> Decimal:
        return Decimal(self.base_amount_paise) / Decimal(100)

    @property
    def tax_amount_rupees(self) -> Decimal:
        return Decimal(self.tax_amount_paise) / Decimal(100)

    @property
    def total_amount_rupees(self) -> Decimal:
        return Decimal(self.total_amount_paise) / Decimal(100)

    @property
    def amount_rupees(self) -> Decimal:
        return Decimal(self.amount_paise) / Decimal(100)

    @property
    def balance_after_rupees(self) -> Decimal:
        return Decimal(self.balance_after_paise) / Decimal(100)

    def __str__(self) -> str:
        return f"{self.order_number} (₹{self.total_amount_rupees} - {self.status})"


class WalletSettings(models.Model):
    wallet = models.OneToOneField(Wallet, on_delete=models.CASCADE, related_name="settings")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet_settings")
    
    low_balance_alert_enabled = models.BooleanField(default=True)
    low_balance_threshold_paise = models.BigIntegerField(default=10000)  # ₹100
    alert_email = models.CharField(max_length=120, blank=True, default="")
    alert_mobile = models.CharField(max_length=32, blank=True, default="")
    
    monthly_spending_limit_paise = models.BigIntegerField(default=0)  # 0 = unlimited
    auto_recharge_enabled = models.BooleanField(default=False)  # Disabled by default
    
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def amount_rupees(self) -> Decimal:
        return Decimal(self.amount_paise) / Decimal(100)

    @property
    def balance_after_rupees(self) -> Decimal:
        return Decimal(self.balance_after_paise) / Decimal(100)

    def __str__(self) -> str:
        return f"WalletSettings(user_id={self.user_id})"


class WithdrawRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PAID = "paid", "Paid"

    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="withdraw_requests")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="withdraw_requests")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    requested_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="withdraw_processed",
    )
    payout_reference = models.CharField(max_length=120, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-requested_at"]
        indexes = [models.Index(fields=["wallet", "status"])]

    @property
    def amount_rupees(self) -> Decimal:
        return Decimal(self.amount_paise) / Decimal(100)

    @property
    def balance_after_rupees(self) -> Decimal:
        return Decimal(self.balance_after_paise) / Decimal(100)

    def __str__(self) -> str:
        return f"{self.wallet_id}:{self.amount}:{self.status}"
