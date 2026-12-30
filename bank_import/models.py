from __future__ import annotations

from django.conf import settings
from django.db import models


class BankImportLog(models.Model):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PREVIEWED = "previewed", "Previewed"
        IMPORTED = "imported", "Imported"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bank_import_logs",
        db_index=True,
    )
    file = models.FileField(upload_to="bank_statements/", blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPLOADED, db_index=True)
    summary = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "bank_import_logs"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "created_at"], name="bankimp_owner_dt_idx"),
            models.Index(fields=["owner", "status", "created_at"], name="bankimp_owner_st_dt_idx"),
        ]

    def __str__(self) -> str:
        return f"BankImport #{self.id} ({self.status})"

    @property
    def target_account_name(self) -> str:
        """Safely returns target account name from summary JSON if present."""
        if not isinstance(self.summary, dict):
            return "General Ledger Import"
        return self.summary.get("target_account_name") or "General Ledger Import"

    @property
    def imported_count(self) -> int:
        """Safely returns number of imported rows from summary JSON."""
        if not isinstance(self.summary, dict):
            return 0
        return self.summary.get("created") or self.summary.get("total_rows") or 0

    @property
    def total_rows_count(self) -> int:
        """Safely returns total statement rows count from summary JSON."""
        if not isinstance(self.summary, dict):
            return 0
        return self.summary.get("total_rows") or 0

    @property
    def skipped_count(self) -> int:
        """Safely returns skipped duplicates count from summary JSON."""
        if not isinstance(self.summary, dict):
            return 0
        return self.summary.get("skipped") or 0

    @property
    def failed_count(self) -> int:
        """Safely returns number of failed rows from summary JSON."""
        if not isinstance(self.summary, dict):
            return 0
        return self.summary.get("failed") or 0


# ==============================================================================
# STEP 58: CONNECTED FINANCE & OPEN-BANKING PLATFORM MODELS
# ==============================================================================

class ConnectedBank(models.Model):
    """
    Financial Institution registry for Connected Finance.
    Represents supported banks and Account Aggregator entities.
    """
    class ProviderType(models.TextChoices):
        DIRECT_API = "direct_api", "Direct Corporate Bank API"
        ACCOUNT_AGGREGATOR = "account_aggregator", "RBI-Regulated Account Aggregator (AA)"
        DATA_PARTNER = "data_partner", "Authorized Statement/Data Partner"
        MANUAL_IMPORT = "manual_import", "Manual Statement File Import"

    name = models.CharField(max_length=150, help_text="Official institution name e.g. HDFC Bank, ICICI Bank, SBI")
    bank_code = models.CharField(max_length=50, unique=True, help_text="Unique bank identifier e.g. HDFC, ICICI, SBI")
    provider_type = models.CharField(max_length=30, choices=ProviderType.choices, default=ProviderType.DIRECT_API)
    logo_url = models.CharField(max_length=255, blank=True, default="")
    supported_account_types = models.JSONField(default=list, blank=True, help_text="e.g. ['current', 'savings', 'overdraft']")
    supports_statements = models.BooleanField(default=True)
    supports_realtime_balance = models.BooleanField(default=True)
    supports_payment_initiation = models.BooleanField(default=False, help_text="Payment initiation requires explicit bank corporate API approval")
    is_active = models.BooleanField(default=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.bank_code}) [{self.get_provider_type_display()}]"


class BankConnection(models.Model):
    """
    Represents a tenant/company's authorized connection to a financial institution.
    Maintains consent lifecycle, token status, and sync health.
    """
    class Status(models.TextChoices):
        INITIATED = "initiated", "Consent Initiated"
        ACTIVE = "active", "Connected & Active"
        EXPIRED = "expired", "Consent Expired"
        REVOKED = "revoked", "Consent Revoked / Disconnected"
        FAILED = "failed", "Authentication / Sync Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bank_connections",
        db_index=True,
    )
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="bank_connections",
    )
    branch = models.ForeignKey(
        "platform_identity.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_connections",
    )
    bank = models.ForeignKey(
        ConnectedBank,
        on_delete=models.PROTECT,
        related_name="connections",
    )

    consent_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    consent_handle = models.CharField(max_length=128, blank=True, default="")
    consent_valid_until = models.DateTimeField(null=True, blank=True)
    consent_scopes = models.JSONField(default=list, blank=True, help_text="e.g. ['STATEMENT_FETCH', 'BALANCE_VIEW']")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED, db_index=True)
    auth_credentials = models.JSONField(default=dict, blank=True, help_text="Encrypted API token references; never store raw passwords or MPINs")

    auto_sync_enabled = models.BooleanField(default=True)
    sync_frequency = models.CharField(max_length=20, default="daily", help_text="daily, hourly, weekly, manual")
    last_synced_at = models.DateTimeField(null=True, blank=True)
    next_sync_due_at = models.DateTimeField(null=True, blank=True)
    last_sync_status = models.CharField(max_length=30, default="never_run")
    last_sync_error = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "status", "bank"]),
        ]

    def __str__(self) -> str:
        return f"{self.bank.name} - {self.owner.username} [{self.status}]"


class BankAccount(models.Model):
    """
    Specific bank account discovered under an active BankConnection.
    Mapped directly to Billentra's LedgerAccount for real-time reconciliation.
    """
    class AccountType(models.TextChoices):
        CURRENT = "current", "Current Account"
        SAVINGS = "savings", "Savings Account"
        OVERDRAFT = "overdraft", "Overdraft / Cash Credit (OD/CC)"
        CREDIT_CARD = "credit_card", "Corporate Credit Card"

    connection = models.ForeignKey(
        BankConnection,
        on_delete=models.CASCADE,
        related_name="accounts",
    )
    account_number_masked = models.CharField(max_length=30, help_text="Masked account e.g. XXXXXX1234")
    account_number_hash = models.CharField(max_length=64, db_index=True, help_text="Secure hash of full account number for uniqueness")
    ifsc_code = models.CharField(max_length=20, blank=True, default="")
    account_holder_name = models.CharField(max_length=150, blank=True, default="")
    account_type = models.CharField(max_length=20, choices=AccountType.choices, default=AccountType.CURRENT)
    currency = models.CharField(max_length=10, default="INR")

    opening_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0.00, help_text="Initial historical opening balance on connection date")
    opening_date = models.DateField(null=True, blank=True)

    current_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0.00)
    available_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0.00)
    balance_as_of = models.DateTimeField(null=True, blank=True)

    # Link to native Billentra Bank Ledger Account
    ledger_account = models.ForeignKey(
        "ledger.LedgerAccount",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="connected_bank_accounts",
        help_text="Mapped General Ledger Bank account in Billentra"
    )

    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_primary", "account_holder_name"]

    def __str__(self) -> str:
        return f"{self.connection.bank.name} - {self.account_number_masked} ({self.get_account_type_display()})"


class BankTransaction(models.Model):
    """
    Immutable, normalized bank transaction records fetched via API or statement sync.
    Provides source-of-truth evidence for matching against Billentra accounting vouchers.
    """
    class TxnType(models.TextChoices):
        CREDIT = "credit", "Credit (Deposit / Inflow)"
        DEBIT = "debit", "Debit (Withdrawal / Outflow)"

    class ReconciliationStatus(models.TextChoices):
        UNRECONCILED = "unreconciled", "Unreconciled"
        MATCHED = "matched", "Reconciled (Matched)"
        SUGGESTED = "suggested", "Suggested Match"
        PARTIAL = "partial", "Partially Matched"
        UNDER_REVIEW = "under_review", "Under Review"
        IGNORED = "ignored", "Ignored"

    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name="transactions",
        db_index=True,
    )
    provider_transaction_id = models.CharField(max_length=128, db_index=True)
    transaction_date = models.DateField(db_index=True)
    value_date = models.DateField(null=True, blank=True)
    transaction_type = models.CharField(max_length=10, choices=TxnType.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=10, default="INR")
    running_balance = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    description = models.TextField(help_text="Raw bank transaction narration")
    reference_number = models.CharField(max_length=100, blank=True, default="", db_index=True, help_text="UTR, RRN, or Cheque number")
    counterparty_name = models.CharField(max_length=150, blank=True, default="")
    counterparty_account = models.CharField(max_length=50, blank=True, default="")

    reconciliation_status = models.CharField(
        max_length=20,
        choices=ReconciliationStatus.choices,
        default=ReconciliationStatus.UNRECONCILED,
        db_index=True,
    )
    matching_confidence = models.FloatField(default=0.0, help_text="0.0 to 1.0 confidence score")
    reconciliation_notes = models.TextField(blank=True, default="")

    # Links to matched accounting records
    matched_invoice = models.ForeignKey("commerce.Invoice", on_delete=models.SET_NULL, null=True, blank=True, related_name="reconciled_bank_txns")
    matched_payment = models.ForeignKey("commerce.Payment", on_delete=models.SET_NULL, null=True, blank=True, related_name="reconciled_bank_txns")
    matched_expense = models.ForeignKey("accounts.Expense", on_delete=models.SET_NULL, null=True, blank=True, related_name="reconciled_bank_txns")
    matched_ledger_entry = models.ForeignKey("ledger.LedgerEntry", on_delete=models.SET_NULL, null=True, blank=True, related_name="reconciled_bank_txns")

    raw_payload = models.JSONField(default=dict, blank=True, help_text="Immutable raw payload received from provider")

    created_at = models.DateTimeField(auto_now_add=True)
    reconciled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-transaction_date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["account", "provider_transaction_id"], name="uniq_bank_acc_txn_id"),
        ]

    def __str__(self) -> str:
        return f"[{self.transaction_type.upper()}] ₹{self.amount} on {self.transaction_date} - {self.reconciliation_status}"


# ==============================================================================
# STEP 58: PAYMENT INITIATION & APPROVAL GOVERNANCE (PHASE 8)
# ==============================================================================

class BankPaymentInitiation(models.Model):
    """
    Maker-checker corporate bank payment initiation with strict auditability.
    Separated strictly from read-only Account Aggregator connections.
    """
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING_APPROVAL = "pending_approval", "Pending Checker Approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PROCESSING = "processing", "Submitted to Bank"
        SUCCESS = "success", "Executed Successfully"
        FAILED = "failed", "Payment Failed"

    account = models.ForeignKey(BankAccount, on_delete=models.CASCADE, related_name="payment_initiations")
    maker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments_initiated")
    checker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="payments_approved")

    beneficiary_name = models.CharField(max_length=150)
    beneficiary_account = models.CharField(max_length=50)
    beneficiary_ifsc = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=10, default="INR")
    purpose = models.CharField(max_length=150, default="Vendor Payment")
    payment_mode = models.CharField(max_length=20, default="NEFT", help_text="NEFT, RTGS, IMPS, UPI")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    bank_reference_id = models.CharField(max_length=128, blank=True, default="")
    utr_number = models.CharField(max_length=100, blank=True, default="")
    idempotency_key = models.CharField(max_length=128, unique=True)

    maker_notes = models.TextField(blank=True, default="")
    checker_notes = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    executed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Payment #{self.id} to {self.beneficiary_name} (₹{self.amount}) [{self.status}]"


class BankAccountOpeningBalance(models.Model):
    """
    Step 69: Strict documentary-backed opening balance control and approval workflow.
    Ensures that bank opening balances and historical adjustments cannot be booked
    without formal supporting documents, certificates, and authorized checker approval.
    """
    class VerificationStatus(models.TextChoices):
        DRAFT = "draft", "Draft / Unverified"
        SUBMITTED = "submitted", "Submitted for Verification"
        VERIFIED = "verified", "Document Verified"
        APPROVED = "approved", "Approved & Posted"
        REJECTED = "rejected", "Rejected"

    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name="opening_balance_records",
        db_index=True,
    )
    opening_balance = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        help_text="Audited opening balance amount as per documentary evidence",
    )
    effective_date = models.DateField(
        help_text="Cut-over / Inception date of the opening balance"
    )
    source_document = models.FileField(
        upload_to="bank_evidence/opening_balances/%Y/%m/",
        null=True,
        blank=True,
        help_text="Upload official bank statement, certificate, or audited balance confirmation",
    )
    document_reference = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Certificate number, CA audit reference, or bank branch stamp ref",
    )
    notes = models.TextField(
        blank=True,
        default="",
        help_text="Detailed explanation of the opening balance source",
    )

    status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.DRAFT,
        db_index=True,
    )

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_bank_opening_balances",
    )
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_bank_opening_balances",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")

    # Link to the authorized opening balance journal voucher once approved
    linked_journal_voucher = models.ForeignKey(
        "ledger.JournalVoucher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_opening_balance_links",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-effective_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.account.connection.bank.name} - ₹{self.opening_balance} as of {self.effective_date} [{self.status}]"



