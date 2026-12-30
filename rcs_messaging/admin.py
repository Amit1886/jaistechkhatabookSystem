from django.contrib import admin

from .models import (
    RCSAgent, RCSBrand, RCSConsent, RCSConversation, RCSMessage,
    RCSProviderAccount, RCSUsageRecord, RCSWebhookReceipt,
)


@admin.register(RCSProviderAccount)
class RCSProviderAccountAdmin(admin.ModelAdmin):
    list_display = ("tenant", "provider_code", "environment", "is_active", "health_status", "updated_at")
    list_filter = ("environment", "is_active", "health_status")
    search_fields = ("tenant__name", "provider_code")
    exclude = ("encrypted_credentials", "webhook_secret")


@admin.register(RCSBrand)
class RCSBrandAdmin(admin.ModelAdmin):
    list_display = ("name", "tenant", "status", "provider_brand_id", "updated_at")
    list_filter = ("status",)
    search_fields = ("name", "tenant__name", "provider_brand_id")


@admin.register(RCSAgent)
class RCSAgentAdmin(admin.ModelAdmin):
    list_display = ("name", "brand", "launch_status", "provider_agent_id", "updated_at")
    list_filter = ("launch_status",)


admin.site.register(RCSConsent)
admin.site.register(RCSConversation)
admin.site.register(RCSMessage)
admin.site.register(RCSWebhookReceipt)
admin.site.register(RCSUsageRecord)
