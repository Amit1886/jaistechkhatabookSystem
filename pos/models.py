from decimal import Decimal
from django.conf import settings
from django.db import models


class POSTerminal(models.Model):
    """
    POS Counter / Terminal representing physical or virtual billing checkout desks.
    """
    class Mode(models.TextChoices):
        PC = "pc", "PC"
        TABLET = "tablet", "Tablet"
        MOBILE = "mobile", "Mobile"

    name = models.CharField(max_length=100)
    terminal_id = models.CharField(max_length=50, unique=True, help_text="Unique counter code, e.g. CNTR-01")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_terminals",
        help_text="Primary owner / tenant creator of this counter"
    )
    assigned_staff = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="assigned_counters",
        help_text="Staff authorized to operate and bill on this counter"
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_counters",
        help_text="Default dispatch warehouse for inventory deductions"
    )
    invoice_prefix = models.CharField(
        max_length=20,
        default="POS-",
        help_text="Custom invoice series prefix, e.g. CNTR1-, POS-"
    )
    invoice_sequence = models.PositiveIntegerField(
        default=1,
        help_text="Running sequence number for counter invoices"
    )
    company_name = models.CharField(
        max_length=120,
        blank=True,
        help_text="Branch or company identifier for multi-counter segregation"
    )
    branch_name = models.CharField(
        max_length=120,
        blank=True,
        help_text="Physical branch location"
    )
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.PC)
    shortcuts = models.JSONField(default=dict, blank=True)
    scanner_feedback_sound = models.BooleanField(default=True)
    scanner_feedback_vibration = models.BooleanField(default=True)
    offline_mode_enabled = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_active", "name"]
        verbose_name = "POS Counter / Terminal"
        verbose_name_plural = "POS Counters & Terminals"

    def __str__(self):
        return f"{self.name} ({self.terminal_id})"

    def generate_next_invoice_number(self):
        """Atomically format and increment next counter invoice number."""
        from django.db.models import F
        from django.utils import timezone
        today_str = timezone.now().strftime("%Y%m%d")
        current_seq = self.invoice_sequence
        num = f"{self.invoice_prefix}{today_str}-{current_seq:04d}"
        POSTerminal.objects.filter(pk=self.pk).update(invoice_sequence=F("invoice_sequence") + 1)
        self.refresh_from_db(fields=["invoice_sequence"])
        return num


class POSSession(models.Model):
    """
    Staff work shift & cash drawer tracking per counter.
    """
    terminal = models.ForeignKey(POSTerminal, on_delete=models.CASCADE, related_name="sessions")
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="pos_sessions")
    opening_cash = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    closing_cash = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    expected_closing_cash = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    cash_difference = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    is_open = models.BooleanField(default=True)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_closed_sessions"
    )
    closing_note = models.TextField(blank=True)
    manager_approval_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-opened_at"]
        verbose_name = "POS Staff Shift / Session"
        verbose_name_plural = "POS Staff Shifts & Sessions"

    def __str__(self):
        status = "OPEN" if self.is_open else "CLOSED"
        return f"Shift #{self.pk} - {self.terminal.name} ({self.cashier}) [{status}]"


class POSCashMovement(models.Model):
    """
    Cash drawer transaction audit: Additions (Float/Pay-in), Withdrawals (Petty Cash/Pay-out),
    Sale Cash collection, and Refund Cash disbursements.
    """
    class MovementType(models.TextChoices):
        PAY_IN = "pay_in", "Cash Addition / Pay-In"
        PAY_OUT = "pay_out", "Cash Withdrawal / Pay-Out"
        SALE = "sale", "Cash Sale Collection"
        REFUND = "refund", "Cash Refund Disbursement"

    session = models.ForeignKey(POSSession, on_delete=models.CASCADE, related_name="cash_movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="authorized_cash_movements"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Cash Drawer Movement"
        verbose_name_plural = "Cash Drawer Movements"

    def __str__(self):
        return f"{self.get_movement_type_display()}: ₹{self.amount} (Shift #{self.session_id})"


class POSCustomerDisplayState(models.Model):
    """
    Live customer-facing display broadcast state for dual-screen or secondary device display.
    Guarantees strict tenant and counter isolation, exposing only customer-safe data.
    """
    terminal = models.OneToOneField(POSTerminal, on_delete=models.CASCADE, related_name="display_state")
    session = models.ForeignKey(POSSession, on_delete=models.SET_NULL, null=True, blank=True)
    active_bill_number = models.CharField(max_length=60, blank=True)
    customer_name = models.CharField(max_length=120, default="Valued Customer")
    items_count = models.PositiveIntegerField(default=0)
    items_data = models.JSONField(
        default=list,
        help_text="Sanitized cart lines: [{name, qty, unit_price, total}] without internal cost data"
    )
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    payment_status = models.CharField(max_length=30, default="SCANNING")
    payment_method = models.CharField(max_length=30, blank=True)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    change_due = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    welcome_message = models.CharField(max_length=255, default="Welcome to Billentra Store")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "POS Customer Display State"
        verbose_name_plural = "POS Customer Display States"

    def __str__(self):
        return f"Customer Display for {self.terminal.name} ({self.payment_status})"


class POSHoldBill(models.Model):
    session = models.ForeignKey(POSSession, on_delete=models.CASCADE, related_name="hold_bills")
    hold_code = models.CharField(max_length=30, unique=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class POSReprintLog(models.Model):
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="pos_reprints")
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    reason = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
