from django.conf import settings
from django.db import models


class Checklist(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        DONE = "done", "Done"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="checklists",
        db_index=True,
    )
    title = models.CharField(max_length=200)
    notes = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    due_date = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "status", "due_date"], name="idx_chk_owner_status_due")]

    def __str__(self) -> str:
        return self.title


class ChecklistItem(models.Model):
    checklist = models.ForeignKey(Checklist, on_delete=models.CASCADE, related_name="items")
    text = models.CharField(max_length=255)
    is_done = models.BooleanField(default=False, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "id"]
        indexes = [models.Index(fields=["checklist", "is_done"], name="idx_chki_chk_done")]

    def __str__(self) -> str:
        return self.text


class QueryTicket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="query_tickets",
        db_index=True,
    )
    subject = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.MEDIUM, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "status", "priority"], name="idx_qry_owner_stat_pri")]

    def __str__(self) -> str:
        return self.subject


# ==============================================================================
# STEP 55: SCHEDULED RECONCILIATION & AUTOMATED REPORT DELIVERY MODELS
# ==============================================================================

class ScheduledReportDelivery(models.Model):
    """
    User-configured schedule for automatic full accounting reconciliation and
    multichannel report delivery (Email, WhatsApp, or both).
    Strict default: Disabled (is_active=False). Requires explicit user activation.
    """
    class Frequency(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"
        QUARTERLY = "quarterly", "Quarterly"
        HALF_YEARLY = "half_yearly", "Half Yearly"
        YEARLY = "yearly", "Yearly"

    class Channel(models.TextChoices):
        EMAIL = "email", "Email Only"
        WHATSAPP = "whatsapp", "WhatsApp Only"
        SMS = "sms", "SMS Only"
        IN_APP = "in_app", "In-App Notification Only"
        BOTH = "both", "Email & WhatsApp"
        ALL = "all", "All Channels (Email, WhatsApp, SMS, In-App)"

    class PolicyMode(models.TextChoices):
        OPTIONAL = "optional", "Optional (User Managed)"
        MANDATORY = "mandatory", "Mandatory (Company Policy Enforced)"

    class PresetType(models.TextChoices):
        BASIC = "basic", "Basic Financial Daily Summary"
        ADVANCED = "advanced", "Advanced Multi-Book Reconciliation"
        ENTERPRISE = "enterprise", "Enterprise Multi-Branch Statutory Close"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scheduled_report_deliveries",
        db_index=True,
    )
    tenant = models.ForeignKey(
        "platform_identity.Tenant",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="scheduled_report_deliveries",
    )
    branch = models.ForeignKey(
        "platform_identity.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scheduled_report_deliveries",
    )

    name = models.CharField(max_length=150, default="Executive Financial Reconciliation")
    is_active = models.BooleanField(default=False, db_index=True, help_text="Default OFF. Must be explicitly enabled by authorized user.")
    frequency = models.CharField(max_length=20, choices=Frequency.choices, default=Frequency.DAILY)
    execution_time = models.TimeField(default="08:00:00", help_text="Execution time in company timezone")
    timezone_name = models.CharField(max_length=64, default="Asia/Kolkata")
    day_of_week = models.IntegerField(default=0, help_text="0=Monday ... 6=Sunday for weekly schedule")
    day_of_month = models.IntegerField(default=1, help_text="1..31 for monthly schedule")

    channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.EMAIL)

    # Policy and Governance controls (Step 55)
    policy_mode = models.CharField(
        max_length=20,
        choices=PolicyMode.choices,
        default=PolicyMode.OPTIONAL,
        db_index=True,
        help_text="Mandatory policy enforces schedule across assigned roles/branches and prevents non-admin deactivation."
    )
    enforced_roles = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Comma-separated roles subject to this mandatory schedule (e.g. COMPANY_ADMIN,ACCOUNTANT,BRANCH_MANAGER)"
    )
    mandatory_enforced_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enforced_report_deliveries",
        help_text="Company administrator who enforced mandatory policy"
    )
    preset_type = models.CharField(
        max_length=30,
        choices=PresetType.choices,
        default=PresetType.BASIC,
        help_text="Setup wizard preset configuration"
    )

    # Recipient verification & ownership
    recipient_emails = models.TextField(blank=True, default="", help_text="Comma-separated verified recipient email addresses")
    recipient_whatsapps = models.TextField(blank=True, default="", help_text="Comma-separated verified E.164 phone numbers for WhatsApp")
    recipient_sms = models.TextField(blank=True, default="", help_text="Comma-separated verified mobile phone numbers for SMS")

    # Content & Attachment selections
    include_roj_namcha = models.BooleanField(default=True)
    include_bank_book = models.BooleanField(default=True)
    include_receipt_report = models.BooleanField(default=True)
    include_trial_balance = models.BooleanField(default=True)
    include_profit_loss = models.BooleanField(default=True)
    include_balance_sheet = models.BooleanField(default=True)

    attach_pdf = models.BooleanField(default=True)
    attach_excel = models.BooleanField(default=True)

    # Reconciliation failure safety
    require_zero_variance = models.BooleanField(default=True, help_text="Never send report if reconciliation has unbalanced variance")
    retry_on_failure = models.BooleanField(default=True)
    max_retries = models.PositiveSmallIntegerField(default=3)

    # Concurrency and Idempotency Lock
    is_locked = models.BooleanField(default=False, help_text="Atomic lock preventing concurrent runs")
    locked_at = models.DateTimeField(null=True, blank=True)
    last_idempotency_key = models.CharField(max_length=128, blank=True, default="", help_text="Idempotency key for period")

    last_run_at = models.DateTimeField(null=True, blank=True)
    last_status = models.CharField(max_length=30, default="never_run", db_index=True)
    last_error_message = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "is_active", "frequency"], name="idx_srd_owner_active_freq"),
        ]

    def __str__(self) -> str:
        status_txt = "Active" if self.is_active else "Paused"
        return f"{self.name} ({self.owner.username}) [{status_txt}]"


class ScheduledDeliveryLog(models.Model):
    """
    Audit log of every automated reconciliation run and multichannel delivery attempt.
    """
    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILED_RECONCILIATION = "failed_reconciliation", "Failed Reconciliation"
        FAILED_DELIVERY = "failed_delivery", "Failed Delivery"
        SKIPPED = "skipped", "Skipped"

    schedule = models.ForeignKey(
        ScheduledReportDelivery,
        on_delete=models.CASCADE,
        related_name="logs",
        db_index=True,
    )
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.SUCCESS, db_index=True)
    is_reconciled = models.BooleanField(default=False)
    variance_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0.00)

    # Delivery confirmations
    email_delivered = models.BooleanField(default=False)
    email_response = models.CharField(max_length=255, blank=True, default="")
    whatsapp_delivered = models.BooleanField(default=False)
    whatsapp_response = models.CharField(max_length=255, blank=True, default="")
    sms_delivered = models.BooleanField(default=False)
    sms_response = models.CharField(max_length=255, blank=True, default="")
    in_app_delivered = models.BooleanField(default=False)
    in_app_response = models.CharField(max_length=255, blank=True, default="")

    summary_metrics = models.JSONField(default=dict, blank=True)
    generated_pdf_name = models.CharField(max_length=255, blank=True, default="")
    generated_excel_name = models.CharField(max_length=255, blank=True, default="")

    error_details = models.TextField(blank=True, default="")
    attempt_count = models.PositiveSmallIntegerField(default=1)
    executed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-executed_at", "-id"]
        indexes = [
            models.Index(fields=["schedule", "status", "executed_at"], name="idx_sdl_sched_stat_exec"),
        ]

    def __str__(self) -> str:
        return f"Log #{self.id} for {self.schedule.name} - {self.status}"


# ==============================================================================
# STEP 55: RECONCILIATION EXCEPTION & APPROVAL WORKFLOW MODELS
# ==============================================================================

class ReconciliationException(models.Model):
    """
    Tracks reconciliation variances, discrepancies, missing vouchers, and anomalies.
    Provides resolution workflows, assignment to finance roles, and full audit trail.
    """
    class Severity(models.TextChoices):
        LOW = "low", "Low (< ₹100 or non-financial mismatch)"
        MEDIUM = "medium", "Medium (₹100 - ₹5,000 variance)"
        HIGH = "high", "High (> ₹5,000 variance or missing tax entry)"
        CRITICAL = "critical", "Critical (Unbalanced Trial Balance or Missing Ledger Transaction)"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_REVIEW = "in_review", "In Review"
        RESOLVED = "resolved", "Resolved"
        REJECTED = "rejected", "Rejected / False Positive"
        ESCALATED = "escalated", "Escalated to Management"

    schedule = models.ForeignKey(
        ScheduledReportDelivery,
        on_delete=models.CASCADE,
        related_name="exceptions",
        db_index=True,
    )
    delivery_log = models.ForeignKey(
        ScheduledDeliveryLog,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exceptions",
    )
    exception_type = models.CharField(
        max_length=64,
        default="trial_balance_unbalanced",
        help_text="Type of discrepancy e.g. trial_balance_unbalanced, payment_without_receipt, invoice_voucher_mismatch"
    )
    severity = models.CharField(
        max_length=20,
        choices=Severity.choices,
        default=Severity.MEDIUM,
        db_index=True,
    )
    discrepancy_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0.00,
        help_text="Mathematical variance amount"
    )
    description = models.TextField(help_text="Detailed description of the accounting variance")
    system_evidence = models.JSONField(
        default=dict,
        blank=True,
        help_text="Machine-readable evidence snapshot from reconciliation engine"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        db_index=True,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_reconciliation_exceptions",
    )
    resolution_notes = models.TextField(blank=True, default="")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_reconciliation_exceptions",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "severity", "created_at"], name="idx_rec_exc_stat_sev"),
        ]

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.exception_type} (₹{self.discrepancy_amount}) - {self.status}"


class ReconciliationApproval(models.Model):
    """
    Formal approval process for reconciliation exceptions, schedule waivers,
    or policy override requests. Requires manager/admin sign-off.
    """
    class Status(models.TextChoices):
        PENDING = "pending", "Pending Approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    exception = models.ForeignKey(
        ReconciliationException,
        on_delete=models.CASCADE,
        related_name="approvals",
        null=True,
        blank=True,
    )
    schedule = models.ForeignKey(
        ScheduledReportDelivery,
        on_delete=models.CASCADE,
        related_name="approvals",
        null=True,
        blank=True,
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reconciliation_approvals_requested",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reconciliation_approvals_handled",
    )
    action_type = models.CharField(
        max_length=50,
        default="exception_resolution",
        help_text="e.g. exception_resolution, schedule_pause, policy_override"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    justification = models.TextField(help_text="Requester's business justification")
    approval_notes = models.TextField(blank=True, default="", help_text="Notes/Comments from the approver")
    created_at = models.DateTimeField(auto_now_add=True)
    acted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="idx_rec_appr_stat_dt"),
        ]

    def __str__(self) -> str:
        return f"Approval #{self.id} [{self.action_type}] - {self.status}"


