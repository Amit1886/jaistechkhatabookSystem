from django.contrib import admin
from .models import (
    UniversalProfile,
    CardTemplate,
    DigitalCard,
    CardBlock,
    CardAnalytics,
    NFCCard,
    PhysicalCardOrder,
    CardAddon,
    UserAddonEntitlement,
)


class CardBlockInline(admin.TabularInline):
    model = CardBlock
    extra = 0
    fields = ("block_type", "title", "order", "is_visible")
    ordering = ("order",)


class NFCCardInline(admin.TabularInline):
    model = NFCCard
    extra = 0
    fields = ("card_uid", "label", "status", "tap_count", "last_tapped_at")
    readonly_fields = ("tap_count", "last_tapped_at")


@admin.register(UniversalProfile)
class UniversalProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "profile_type", "owner", "phone", "email", "is_active", "created_at")
    list_filter = ("profile_type", "is_active", "created_at")
    search_fields = ("display_name", "headline", "email", "phone", "owner__username", "owner__email")
    readonly_fields = ("created_at", "updated_at")


@admin.register(CardTemplate)
class CardTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "theme_mode", "primary_color", "accent_color", "is_system", "created_at")
    list_filter = ("theme_mode", "is_system")
    search_fields = ("name", "slug")


@admin.register(DigitalCard)
class DigitalCardAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "profile", "template", "visibility", "is_active", "views_count", "shares_count", "created_at")
    list_filter = ("visibility", "is_active", "template", "created_at")
    search_fields = ("title", "slug", "profile__display_name")
    readonly_fields = ("views_count", "shares_count", "security_token", "created_at", "updated_at")
    inlines = [CardBlockInline, NFCCardInline]


@admin.register(CardBlock)
class CardBlockAdmin(admin.ModelAdmin):
    list_display = ("card", "block_type", "title", "order", "is_visible")
    list_filter = ("block_type", "is_visible")
    search_fields = ("card__title", "title")


@admin.register(NFCCard)
class NFCCardAdmin(admin.ModelAdmin):
    list_display = ("card_uid", "digital_card", "label", "status", "tap_count", "last_tapped_at", "activated_at")
    list_filter = ("status", "created_at")
    search_fields = ("card_uid", "label", "digital_card__title")
    readonly_fields = ("tap_count", "last_tapped_at", "created_at", "updated_at")
    actions = ["mark_active", "mark_inactive", "mark_lost"]

    @admin.action(description="Activate selected NFC cards")
    def mark_active(self, request, queryset):
        for card in queryset:
            card.activate()

    @admin.action(description="Deactivate selected NFC cards")
    def mark_inactive(self, request, queryset):
        for card in queryset:
            card.deactivate()

    @admin.action(description="Report selected NFC cards as Lost")
    def mark_lost(self, request, queryset):
        for card in queryset:
            card.report_lost(notes="Reported via Admin")


@admin.register(PhysicalCardOrder)
class PhysicalCardOrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "user", "custom_name_on_card", "card_material", "amount", "order_status", "payment_status", "nfc_encoding_status", "created_at")
    list_filter = ("order_status", "payment_status", "card_material", "nfc_encoding_status")
    search_fields = ("order_number", "custom_name_on_card", "shipping_phone", "tracking_number", "user__username")
    readonly_fields = ("order_number", "created_at", "updated_at")
    actions = ["mark_manufacturing", "mark_qa_encoded", "mark_shipped"]

    @admin.action(description="Move to Manufacturing")
    def mark_manufacturing(self, request, queryset):
        queryset.update(order_status=PhysicalCardOrder.OrderStatus.MANUFACTURING)

    @admin.action(description="Mark Encoded & Hardware Verified")
    def mark_qa_encoded(self, request, queryset):
        queryset.update(
            order_status=PhysicalCardOrder.OrderStatus.QA,
            nfc_encoding_status=PhysicalCardOrder.EncodingStatus.VERIFIED,
        )

    @admin.action(description="Mark Shipped")
    def mark_shipped(self, request, queryset):
        queryset.update(order_status=PhysicalCardOrder.OrderStatus.SHIPPED)


@admin.register(CardAddon)
class CardAddonAdmin(admin.ModelAdmin):
    list_display = ("name", "key", "price", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "key")


@admin.register(UserAddonEntitlement)
class UserAddonEntitlementAdmin(admin.ModelAdmin):
    list_display = ("user", "addon", "is_active", "expires_at", "created_at")
    list_filter = ("is_active", "addon")
    search_fields = ("user__username", "addon__name")


@admin.register(CardAnalytics)
class CardAnalyticsAdmin(admin.ModelAdmin):
    list_display = ("card", "event_type", "ip_hash", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("card__title", "ip_hash")
    readonly_fields = ("card", "event_type", "ip_hash", "user_agent", "metadata", "created_at")


from .models import ShopNFCPoint


@admin.register(ShopNFCPoint)
class ShopNFCPointAdmin(admin.ModelAdmin):
    list_display = ("point_uid", "label", "digital_card", "kiosk_id", "status", "tap_count", "last_tapped_at")
    list_filter = ("status", "created_at")
    search_fields = ("point_uid", "label", "digital_card__title", "kiosk_id")
    readonly_fields = ("tap_count", "last_tapped_at", "created_at", "updated_at")
