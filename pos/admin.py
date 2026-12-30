from django.contrib import admin
from .models import (
    POSTerminal,
    POSSession,
    POSCashMovement,
    POSCustomerDisplayState,
    POSHoldBill,
    POSReprintLog,
)


@admin.register(POSTerminal)
class POSTerminalAdmin(admin.ModelAdmin):
    list_display = ("name", "terminal_id", "user", "warehouse", "invoice_prefix", "is_active", "created_at")
    list_filter = ("is_active", "mode")
    search_fields = ("name", "terminal_id", "company_name", "branch_name")
    filter_horizontal = ("assigned_staff",)


@admin.register(POSSession)
class POSSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "terminal", "cashier", "opening_cash", "closing_cash", "expected_closing_cash", "cash_difference", "is_open", "opened_at", "closed_at")
    list_filter = ("is_open", "terminal")
    search_fields = ("terminal__name", "terminal__terminal_id", "cashier__username")


@admin.register(POSCashMovement)
class POSCashMovementAdmin(admin.ModelAdmin):
    list_display = ("id", "session", "movement_type", "amount", "performed_by", "created_at")
    list_filter = ("movement_type", "created_at")
    search_fields = ("reason", "session__terminal__name")


@admin.register(POSCustomerDisplayState)
class POSCustomerDisplayStateAdmin(admin.ModelAdmin):
    list_display = ("terminal", "active_bill_number", "customer_name", "grand_total", "payment_status", "updated_at")
    search_fields = ("terminal__name", "active_bill_number", "customer_name")


admin.site.register(POSHoldBill)
admin.site.register(POSReprintLog)
