from django.contrib import admin
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder, WalletSettings, WithdrawRequest


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "balance_rupees", "balance_paise", "currency", "is_active", "updated_at")
    search_fields = ("user__username", "user__email", "user__mobile")
    list_filter = ("currency", "is_active")
    readonly_fields = ("balance_paise", "total_credited_paise", "total_debited_paise", "total_refunded_paise", "created_at", "updated_at")

    def balance_rupees(self, obj):
        return f"₹{obj.balance_rupees:.2f}"
    balance_rupees.short_description = "Balance (INR)"


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "wallet", "entry_type", "formatted_amount", "service_code", "status", "idempotency_key", "created_at")
    list_filter = ("entry_type", "service_code", "status")
    search_fields = ("reference", "idempotency_key", "description", "wallet__user__username")
    readonly_fields = (
        "wallet", "entry_type", "amount", "amount_paise", "balance_before_paise",
        "balance_after_paise", "service_code", "service_tx_id", "source", "reference",
        "idempotency_key", "status", "description", "created_by", "metadata", "created_at"
    )

    def formatted_amount(self, obj):
        return f"₹{obj.amount_paise / 100:.2f}"
    formatted_amount.short_description = "Amount"

    def has_delete_permission(self, request, obj=None):
        # Strictly immutable financial ledger
        return False


@admin.register(WalletRechargeOrder)
class WalletRechargeOrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "user", "formatted_total", "payment_method", "gateway_provider", "status", "created_at", "settled_at")
    list_filter = ("status", "payment_method", "gateway_provider")
    search_fields = ("order_number", "gateway_order_id", "gateway_payment_id", "user__username")
    readonly_fields = ("order_number", "created_at", "updated_at")

    def formatted_total(self, obj):
        return f"₹{obj.total_amount_rupees:.2f}"
    formatted_total.short_description = "Total (incl. GST)"


@admin.register(WalletSettings)
class WalletSettingsAdmin(admin.ModelAdmin):
    list_display = ("user", "low_balance_alert_enabled", "low_balance_threshold_rupees", "auto_recharge_enabled")

    def low_balance_threshold_rupees(self, obj):
        return f"₹{obj.low_balance_threshold_paise / 100:.2f}"
    low_balance_threshold_rupees.short_description = "Threshold"


@admin.register(WithdrawRequest)
class WithdrawRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "wallet", "user", "amount", "status", "requested_at", "processed_at")
    list_filter = ("status",)
