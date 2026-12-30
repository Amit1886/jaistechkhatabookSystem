from django.contrib import admin
from django.utils.html import format_html

from .models import (
    SMSCreditPackage,
    SMSLog,
    SMSProviderSettings,
    SMSRechargeOrder,
    SMSTemplate,
    SMSWallet,
    SMSWalletTransaction,
)


@admin.register(SMSProviderSettings)
class SMSProviderSettingsAdmin(admin.ModelAdmin):
    list_display = ("provider_badge", "sender_id", "status_badge", "last_configured_by", "updated_at")
    list_filter = ("provider", "is_active")
    search_fields = ("sender_id", "provider")
    readonly_fields = ("created_by", "updated_by", "created_at", "updated_at")
    fieldsets = (
        ("Provider Credentials & Configuration", {
            "fields": ("provider", "sender_id", "api_key", "is_active"),
            "description": "Sensitive credentials are encrypted and masked in audit views.",
        }),
        ("Audit & Attribution Trail", {
            "fields": ("created_by", "updated_by", "created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    def save_model(self, request, obj, form, change):
        if not change or not obj.created_by:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    @admin.display(description="Provider")
    def provider_badge(self, obj):
        return format_html(
            '<span class="badge bg-primary text-white" style="font-weight:600; padding:4px 8px; border-radius:4px;">{}</span>',
            obj.get_provider_display(),
        )

    @admin.display(description="Status")
    def status_badge(self, obj):
        if obj.is_active:
            return format_html('<span class="badge bg-success" style="padding:4px 8px; border-radius:4px;">Active</span>')
        return format_html('<span class="badge bg-secondary" style="padding:4px 8px; border-radius:4px;">Inactive</span>')

    @admin.display(description="Configured By (Admin)")
    def last_configured_by(self, obj):
        user = obj.updated_by or obj.created_by
        if user:
            role = "Superadmin" if user.is_superuser else ("Staff" if user.is_staff else "User")
            return format_html('<strong>{}</strong> <span class="badge bg-info text-dark" style="font-size:0.75rem;">{}</span>', user.username, role)
        return format_html('<span class="text-muted">System Default</span>')


@admin.register(SMSTemplate)
class SMSTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "template_type_badge", "dlt_id_display", "status_badge", "created_by_user", "updated_at")
    list_filter = ("template_type", "enabled")
    search_fields = ("title", "message_text", "dlt_template_id")
    readonly_fields = ("created_by", "updated_by", "created_at", "updated_at")
    fieldsets = (
        ("Template Definition", {
            "fields": ("title", "template_type", "message_text", "image_url", "dlt_template_id", "enabled"),
        }),
        ("Audit & Ownership", {
            "fields": ("created_by", "updated_by", "created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    def save_model(self, request, obj, form, change):
        if not change or not obj.created_by:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    @admin.display(description="Type")
    def template_type_badge(self, obj):
        color_map = {
            "order": "info",
            "invoice": "primary",
            "voucher": "warning",
            "billing": "success",
            "otp": "danger",
            "promotional": "secondary",
            "alert": "dark",
        }
        color = color_map.get(obj.template_type, "secondary")
        return format_html(
            '<span class="badge bg-{}" style="padding:4px 8px; border-radius:4px;">{}</span>',
            color,
            obj.get_template_type_display(),
        )

    @admin.display(description="DLT ID")
    def dlt_id_display(self, obj):
        if obj.dlt_template_id:
            return format_html('<code>{}</code>', obj.dlt_template_id)
        return format_html('<span class="text-muted">-</span>')

    @admin.display(description="Status")
    def status_badge(self, obj):
        if obj.enabled:
            return format_html('<span class="badge bg-success" style="padding:4px 8px; border-radius:4px;">Enabled</span>')
        return format_html('<span class="badge bg-danger" style="padding:4px 8px; border-radius:4px;">Disabled</span>')

    @admin.display(description="Author / Creator")
    def created_by_user(self, obj):
        if obj.created_by:
            role = "Admin" if obj.created_by.is_superuser else "Staff"
            return format_html('<strong>{}</strong> <small class="text-muted">({})</small>', obj.created_by.username, role)
        return format_html('<span class="text-muted">System Default</span>')


@admin.register(SMSLog)
class SMSLogAdmin(admin.ModelAdmin):
    list_display = (
        "timestamp",
        "sender_tenant_user",
        "masked_mobile_display",
        "template",
        "credits_badge",
        "status_badge",
        "refund_badge",
    )
    list_filter = ("status", "template", "provider", "refund_status")
    search_fields = ("mobile", "message", "response", "user__username", "user__mobile", "idempotency_key")
    readonly_fields = (
        "user",
        "mobile",
        "message",
        "template",
        "status",
        "provider",
        "credits_deducted",
        "idempotency_key",
        "refund_status",
        "response",
        "timestamp",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="Sender User / Tenant")
    def sender_tenant_user(self, obj):
        if obj.user:
            role_badge = "Admin" if obj.user.is_superuser else "Tenant User"
            badge_color = "secondary" if obj.user.is_superuser else "primary"
            return format_html(
                '<strong>{}</strong> <span class="badge bg-{}" style="font-size:0.75rem;">{}</span>',
                obj.user.username,
                badge_color,
                role_badge,
            )
        return format_html('<span class="text-muted">Automated / System Event</span>')

    @admin.display(description="Recipient Mobile")
    def masked_mobile_display(self, obj):
        return format_html('<code>{}</code>', obj.masked_mobile)

    @admin.display(description="Credits")
    def credits_badge(self, obj):
        return format_html('<span class="badge bg-info text-dark">{} cr</span>', obj.credits_deducted)

    @admin.display(description="Status")
    def status_badge(self, obj):
        color_map = {
            "sent": "success",
            "delivered": "primary",
            "failed": "danger",
            "skipped": "secondary",
            "pending": "warning",
        }
        color = color_map.get(obj.status, "secondary")
        return format_html('<span class="badge bg-{}" style="padding:4px 8px; border-radius:4px;">{}</span>', color, obj.status.upper())

    @admin.display(description="Refund")
    def refund_badge(self, obj):
        if obj.refund_status == "refunded":
            return format_html('<span class="badge bg-warning text-dark">Refunded</span>')
        return format_html('<span class="text-muted">-</span>')


@admin.register(SMSWallet)
class SMSWalletAdmin(admin.ModelAdmin):
    list_display = ("user_display", "balance_credits", "total_purchased_credits", "total_consumed_credits", "total_failed_refunded_credits", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("user__username", "user__email", "user__mobile")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="User / Account")
    def user_display(self, obj):
        role = "Superadmin" if obj.user.is_superuser else "Tenant User"
        return format_html('<strong>{}</strong> <small class="text-muted">({})</small>', obj.user.username, role)


@admin.register(SMSWalletTransaction)
class SMSWalletTransactionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user_display", "tx_type_badge", "credits_display", "balance_after", "reference")
    list_filter = ("tx_type",)
    search_fields = ("wallet__user__username", "reference", "idempotency_key", "description")
    readonly_fields = ("wallet", "tx_type", "credits", "balance_after", "reference", "idempotency_key", "description", "metadata", "created_by", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="Account")
    def user_display(self, obj):
        return obj.wallet.user.username

    @admin.display(description="Type")
    def tx_type_badge(self, obj):
        color_map = {
            "recharge": "success",
            "consumption": "danger",
            "refund": "warning text-dark",
            "admin_adj": "info text-dark",
            "bonus": "primary",
        }
        color = color_map.get(obj.tx_type, "secondary")
        return format_html('<span class="badge bg-{}">{}</span>', color, obj.get_tx_type_display())

    @admin.display(description="Credits")
    def credits_display(self, obj):
        if obj.credits > 0:
            return format_html('<span class="text-success fw-bold">+{} cr</span>', obj.credits)
        return format_html('<span class="text-danger fw-bold">{} cr</span>', obj.credits)


@admin.register(SMSCreditPackage)
class SMSCreditPackageAdmin(admin.ModelAdmin):
    list_display = ("name", "credits", "base_price", "tax_amount", "total_price", "rate_per_sms", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name", "description")


@admin.register(SMSRechargeOrder)
class SMSRechargeOrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "user", "credits", "total_amount", "status_badge", "payment_gateway", "gateway_payment_id", "created_at")
    list_filter = ("status", "payment_gateway")
    search_fields = ("order_number", "user__username", "gateway_payment_id", "gateway_order_id")
    readonly_fields = ("order_number", "user", "package", "credits", "base_amount", "tax_amount", "total_amount", "currency", "payment_gateway", "gateway_order_id", "gateway_payment_id", "idempotency_key", "metadata", "settled_at", "created_at", "updated_at")

    @admin.display(description="Status")
    def status_badge(self, obj):
        color_map = {
            "pending": "warning text-dark",
            "success": "success",
            "failed": "danger",
            "cancelled": "secondary",
        }
        color = color_map.get(obj.status, "secondary")
        return format_html('<span class="badge bg-{}">{}</span>', color, obj.get_status_display())
