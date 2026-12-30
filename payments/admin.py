from django.contrib import admin
from .models import DailyCashSummary, PaymentTransaction, TenantPaymentGatewayConfig, PaymentWebhookEventLog, PaymentGatewayProvider


@admin.register(PaymentGatewayProvider)
class PaymentGatewayProviderAdmin(admin.ModelAdmin):
    list_display = ("display_name", "provider_code", "provider_category", "display_priority", "is_enabled", "is_maintenance_mode")
    list_editable = ("display_priority", "is_enabled", "is_maintenance_mode")
    search_fields = ("display_name", "provider_code", "description")
    list_filter = ("provider_category", "is_enabled", "is_maintenance_mode")
    fieldsets = (
        ("Basic Info", {
            "fields": ("provider_code", "display_name", "provider_category", "description", "logo_icon")
        }),
        ("Official Verified URLs", {
            "fields": ("signup_url", "official_website", "developer_documentation_url", "support_url")
        }),
        ("Country & Currency Support", {
            "fields": ("supported_countries", "supported_currencies", "supported_payment_methods", "supported_environments")
        }),
        ("Dynamic Credential Schema", {
            "fields": ("credential_schema",)
        }),
        ("Display & Operational Controls", {
            "fields": ("display_priority", "is_enabled", "is_maintenance_mode", "maintenance_message")
        }),
    )


@admin.register(TenantPaymentGatewayConfig)
class TenantPaymentGatewayConfigAdmin(admin.ModelAdmin):
    list_display = ("tenant", "provider", "environment", "is_active", "is_live_selected", "last_test_status", "updated_at")
    list_filter = ("provider", "environment", "is_active", "is_live_selected")
    search_fields = ("tenant__name", "provider", "key_display")


@admin.register(PaymentWebhookEventLog)
class PaymentWebhookEventLogAdmin(admin.ModelAdmin):
    list_display = ("tenant", "provider", "event_id", "processed", "response_code", "created_at")
    list_filter = ("provider", "processed", "response_code")
    search_fields = ("event_id", "tenant__name")


admin.site.register(PaymentTransaction)
admin.site.register(DailyCashSummary)
