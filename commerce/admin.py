from django.contrib import admin
from django.contrib import messages
from django.db.models import Q
from khataapp.models import Party
from .models import (
    Warehouse, Category, Product, Stock,
    ChatThread, ChatMessage,
    Order, OrderItem, Invoice, Payment, Notification,
    Quotation, QuotationItem, QuotationAuditLog,
    SyncQueue,
    SyncMapping,
    SyncedInvoice,
    SyncedObject,
    Coupon, UserCoupon, CouponUsage,
    CommerceAISettings, WhatsAppOrderInbox,
    WhatsAppSession, WhatsAppCartItem
)
from core.services.business_context import resolve_business_owner
from commerce.services.quotations import (
    QuotationConversionError,
    convert_quotation_to_order_now,
    transition_status,
)


class TenantPartyFilter(admin.SimpleListFilter):
    title = "party"
    parameter_name = "party"

    def lookups(self, request, model_admin):
        parties = Party.objects.all()
        if not request.user.is_superuser:
            owner = resolve_business_owner(request.user)
            if owner is None:
                return ()
            parties = parties.filter(owner_id=owner.id)
        return tuple((party.id, party.name) for party in parties.order_by("name"))

    def queryset(self, request, queryset):
        if self.value():
            try:
                party_id = int(self.value())
            except (TypeError, ValueError):
                return queryset.none()
            return queryset.filter(party_id=party_id)
        return queryset


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "capacity", "created_at")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "sku", "gst_rate", "owner")
    search_fields = ("name", "sku")


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("product", "warehouse", "quantity", "updated_at")


@admin.register(ChatThread)
class ChatThreadAdmin(admin.ModelAdmin):
    list_display = ("party", "created_at")


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("thread", "sent_by", "text", "created_at")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "party", "quotation_reference", "conversion_audit", "status", "created_at", "owner")
    list_filter = ("status", "created_at", TenantPartyFilter)
    search_fields = ("invoice_number", "party__name", "party__mobile", "party__email", "order_source", "owner__email")
    readonly_fields = ("quotation",)

    def get_queryset(self, request):
        queryset = super().get_queryset(request).select_related(
            "party", "owner", "quotation", "quotation__converted_by"
        )
        if request.user.is_superuser:
            return queryset.prefetch_related("quotation__audit_logs__performed_by")
        owner = resolve_business_owner(request.user)
        if owner is None:
            return queryset.none()
        return queryset.filter(party__owner_id=owner.id).filter(
            Q(owner_id=owner.id) | Q(owner__isnull=True)
        ).prefetch_related("quotation__audit_logs__performed_by")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            owner = resolve_business_owner(request.user)
            if owner is None:
                kwargs["queryset"] = db_field.remote_field.model._default_manager.none()
            elif db_field.name == "party":
                kwargs["queryset"] = db_field.remote_field.model._default_manager.filter(owner_id=owner.id)
            elif db_field.name == "owner":
                kwargs["queryset"] = db_field.remote_field.model._default_manager.filter(pk=owner.id)
            elif db_field.name == "assigned_to":
                kwargs["queryset"] = db_field.remote_field.model._default_manager.filter(
                    Q(pk=owner.id) | Q(parent_id=owner.id)
                )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    @admin.display(description="Source quotation")
    def quotation_reference(self, obj):
        if not obj.quotation_id:
            return "-"
        return obj.quotation.quotation_number or f"#{obj.quotation_id}"

    @admin.display(description="Conversion actor / time")
    def conversion_audit(self, obj):
        if not obj.quotation_id:
            return "-"
        for entry in obj.quotation.audit_logs.all():
            if (entry.action or "").lower() == "convert":
                actor = entry.performed_by or "System"
                return f"{actor} / {entry.performed_at:%Y-%m-%d %H:%M}"
        if obj.quotation.converted_at:
            actor = obj.quotation.converted_by or "System"
            return f"{actor} / {obj.quotation.converted_at:%Y-%m-%d %H:%M}"
        return "-"


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product", "qty", "price")

    def get_queryset(self, request):
        queryset = super().get_queryset(request).select_related("order__party", "order__owner")
        if request.user.is_superuser:
            return queryset
        owner = resolve_business_owner(request.user)
        if owner is None:
            return queryset.none()
        return queryset.filter(
            order__party__owner_id=owner.id
        ).filter(Q(order__owner_id=owner.id) | Q(order__owner__isnull=True))

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            owner = resolve_business_owner(request.user)
            if owner is None:
                kwargs["queryset"] = db_field.remote_field.model._default_manager.none()
            elif db_field.name == "order":
                kwargs["queryset"] = Order.objects.filter(
                    party__owner_id=owner.id
                ).filter(Q(owner_id=owner.id) | Q(owner__isnull=True))
            elif db_field.name == "product":
                kwargs["queryset"] = Product.objects.filter(owner_id=owner.id)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "order", "amount", "status", "created_at")
    search_fields = ("number", "order__id", "order__party__name")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("invoice", "amount", "method", "reference", "created_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("message", "is_read", "created_at")


@admin.register(SyncQueue)
class SyncQueueAdmin(admin.ModelAdmin):
    list_display = ("model_name", "object_id", "action", "synced", "attempts", "created_at", "updated_at")
    list_filter = ("model_name", "action", "synced", "created_at")
    search_fields = ("model_name", "object_id")


@admin.register(SyncMapping)
class SyncMappingAdmin(admin.ModelAdmin):
    list_display = ("device_id", "model_name", "local_id", "cloud_id", "updated_at")
    list_filter = ("model_name", "device_id")
    search_fields = ("device_id", "model_name", "local_id", "cloud_id")


@admin.register(SyncedInvoice)
class SyncedInvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "received_at", "updated_at")
    search_fields = ("number",)
    readonly_fields = ("received_at", "updated_at")


@admin.register(SyncedObject)
class SyncedObjectAdmin(admin.ModelAdmin):
    list_display = ("model_name", "local_id", "action", "device_id", "updated_at")
    list_filter = ("model_name", "action", "device_id")
    search_fields = ("model_name", "local_id", "device_id")
    readonly_fields = ("received_at", "updated_at")


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "title", "code", "coupon_type",
        "discount_value", "usage_limit",
        "is_active", "valid_until"
    )
    list_filter = ("coupon_type", "is_active", "valid_from", "valid_until")
    search_fields = ("title", "code")
    readonly_fields = ("created_at", "updated_at")


@admin.register(UserCoupon)
class UserCouponAdmin(admin.ModelAdmin):
    list_display = ("user", "coupon", "is_used", "assigned_at")
    list_filter = ("is_used", "assigned_at")
    search_fields = ("user__username", "coupon__code")


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = ("coupon", "user", "order", "discount_amount", "used_at")
    list_filter = ("used_at",)
    search_fields = ("coupon__code", "user__username")


@admin.register(CommerceAISettings)
class CommerceAISettingsAdmin(admin.ModelAdmin):
    list_display = (
        "fast_daily_sales",
        "medium_daily_sales",
        "slow_daily_sales",
        "safety_factor",
        "default_budget",
        "default_target_days",
        "updated_at",
    )


@admin.register(WhatsAppOrderInbox)
class WhatsAppOrderInboxAdmin(admin.ModelAdmin):
    list_display = (
        "id", "mobile_number", "customer_name",
        "status", "created_at", "order"
    )
    list_filter = ("status", "created_at")
    search_fields = ("mobile_number", "customer_name", "raw_message")


@admin.register(WhatsAppSession)
class WhatsAppSessionAdmin(admin.ModelAdmin):
    list_display = (
        "mobile_number", "owner", "party",
        "state", "selected_payment_mode",
        "last_message_at"
    )
    list_filter = ("state",)
    search_fields = ("mobile_number",)


@admin.register(WhatsAppCartItem)
class WhatsAppCartItemAdmin(admin.ModelAdmin):
    list_display = ("session", "product", "quantity", "unit_price")


class QuotationItemInline(admin.TabularInline):
    model = QuotationItem
    extra = 0
    fields = ("product", "qty", "rate", "discount", "tax", "total", "warehouse")
    readonly_fields = ("total",)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "product" and not request.user.is_superuser:
            owner = resolve_business_owner(request.user)
            kwargs["queryset"] = Product.objects.filter(owner_id=owner.id) if owner else Product.objects.none()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class QuotationAuditLogInline(admin.TabularInline):
    model = QuotationAuditLog
    extra = 0
    can_delete = False
    fields = ("performed_at", "action", "from_status", "to_status", "performed_by", "note")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.action(description="Approve selected quotations")
def approve_selected(modeladmin, request, queryset):
    ok = 0
    skipped = 0
    failures = []
    for q in queryset.all():
        try:
            transition_status(
                quotation_id=q.id,
                to_status=Quotation.Status.APPROVED,
                performed_by=request.user,
                action="approve",
                note="Approved (admin)",
            )
            ok += 1
        except ValueError as exc:
            skipped += 1
            failures.append(f"#{q.id}: {exc}")
    summary = f"Approved: {ok}, Skipped: {skipped}."
    if failures:
        summary = f"{summary} " + " | ".join(failures[:5])
        if len(failures) > 5:
            summary += f" | and {len(failures) - 5} more."
    modeladmin.message_user(
        request,
        summary,
        level=messages.WARNING if skipped else messages.SUCCESS,
    )


@admin.action(description="Reject selected quotations")
def reject_selected(modeladmin, request, queryset):
    ok = 0
    skipped = 0
    failures = []
    for q in queryset.all():
        try:
            transition_status(
                quotation_id=q.id,
                to_status=Quotation.Status.REJECTED,
                performed_by=request.user,
                action="reject",
                note="Rejected (admin)",
            )
            ok += 1
        except ValueError as exc:
            skipped += 1
            failures.append(f"#{q.id}: {exc}")
    summary = f"Rejected: {ok}, Skipped: {skipped}."
    if failures:
        summary = f"{summary} " + " | ".join(failures[:5])
        if len(failures) > 5:
            summary += f" | and {len(failures) - 5} more."
    modeladmin.message_user(
        request,
        summary,
        level=messages.WARNING if skipped else messages.SUCCESS,
    )


@admin.action(description="Convert selected quotations to orders")
def convert_selected(modeladmin, request, queryset):
    ok = 0
    skipped = 0
    failures = []
    for q in queryset.all():
        try:
            convert_quotation_to_order_now(
                quotation_id=q.id,
                performed_by=request.user,
                request=request,
            )
            ok += 1
        except QuotationConversionError as exc:
            skipped += 1
            failures.append(f"#{q.id}: {exc}")
    summary = f"Converted: {ok}, Skipped: {skipped}."
    if failures:
        summary = f"{summary} " + " | ".join(failures[:5])
        if len(failures) > 5:
            summary += f" | and {len(failures) - 5} more."
    modeladmin.message_user(
        request,
        summary,
        level=messages.WARNING if skipped else messages.SUCCESS,
    )


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = (
        "quotation_number",
        "party",
        "date",
        "valid_till",
        "status",
        "total_amount",
        "created_by",
        "created_at",
        "converted_order",
        "conversion_actor",
        "converted_at",
    )
    list_filter = ("status", "date", TenantPartyFilter)
    search_fields = ("quotation_number", "party__name")
    inlines = [QuotationItemInline, QuotationAuditLogInline]
    actions = [approve_selected, reject_selected, convert_selected]

    def get_queryset(self, request):
        queryset = super().get_queryset(request).select_related(
            "party", "created_by", "converted_order", "converted_by"
        ).prefetch_related("audit_logs__performed_by")
        if request.user.is_superuser:
            return queryset
        owner = resolve_business_owner(request.user)
        if owner is None:
            return queryset.none()
        return queryset.filter(party__owner_id=owner.id)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            owner = resolve_business_owner(request.user)
            if owner is None:
                kwargs["queryset"] = db_field.remote_field.model._default_manager.none()
            elif db_field.name == "party":
                kwargs["queryset"] = db_field.remote_field.model._default_manager.filter(owner_id=owner.id)
            elif db_field.name == "created_by":
                kwargs["queryset"] = db_field.remote_field.model._default_manager.filter(
                    Q(pk=owner.id) | Q(parent_id=owner.id)
                )
            elif db_field.name == "converted_order":
                kwargs["queryset"] = Order.objects.filter(
                    party__owner_id=owner.id
                ).filter(Q(owner_id=owner.id) | Q(owner__isnull=True))
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def _conversion_entry(self, obj):
        return next(
            (entry for entry in obj.audit_logs.all() if (entry.action or "").lower() == "convert"),
            None,
        )

    @admin.display(description="Converted by")
    def conversion_actor(self, obj):
        entry = self._conversion_entry(obj)
        if entry:
            return entry.performed_by or "System"
        if obj.converted_at:
            return obj.converted_by or "System"
        return "-"

    @admin.display(description="Converted at")
    def converted_at(self, obj):
        entry = self._conversion_entry(obj)
        return entry.performed_at if entry else obj.converted_at


@admin.register(QuotationItem)
class QuotationItemAdmin(admin.ModelAdmin):
    list_display = ("quotation", "product", "qty", "rate", "discount", "tax", "total", "warehouse")
    list_filter = ("quotation__status", "quotation__date")
    search_fields = ("quotation__quotation_number", "product__name", "quotation__party__name")

    def get_queryset(self, request):
        queryset = super().get_queryset(request).select_related("quotation__party", "product")
        if request.user.is_superuser:
            return queryset
        owner = resolve_business_owner(request.user)
        if owner is None:
            return queryset.none()
        return queryset.filter(quotation__party__owner_id=owner.id)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            owner = resolve_business_owner(request.user)
            if owner is None:
                kwargs["queryset"] = db_field.remote_field.model._default_manager.none()
            elif db_field.name == "quotation":
                kwargs["queryset"] = Quotation.objects.filter(party__owner_id=owner.id)
            elif db_field.name == "product":
                kwargs["queryset"] = Product.objects.filter(owner_id=owner.id)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
