from __future__ import annotations

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class SupplierProduct(models.Model):
    """
    Explicit mapping between a Product and multiple Suppliers (Parties).

    Note: Supplier master data is stored in `khataapp.Party` with `party_type='supplier'`.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_products",
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.CASCADE,
        related_name="supplier_products",
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="supplier_products",
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    moq = models.PositiveIntegerField(default=1, verbose_name="Minimum order qty")
    delivery_days = models.PositiveIntegerField(default=1)
    supplier_sku = models.CharField(max_length=100, blank=True, default="", verbose_name="Supplier SKU")
    credit_days = models.PositiveIntegerField(default=0, verbose_name="Credit Days")
    is_preferred = models.BooleanField(default=False, verbose_name="Preferred Supplier")
    effective_from = models.DateField(null=True, blank=True, verbose_name="Effective From")
    effective_to = models.DateField(null=True, blank=True, verbose_name="Effective To")
    currency = models.CharField(max_length=10, default="INR", verbose_name="Currency")
    tax_inclusive = models.BooleanField(default=False, verbose_name="Tax Inclusive")
    freight_charges = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), verbose_name="Freight Charges")
    last_updated = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner", "supplier", "product")
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "product"],
                condition=models.Q(is_preferred=True),
                name="unique_preferred_supplier_per_product",
            )
        ]
        indexes = [
            models.Index(fields=["owner", "product"]),
            models.Index(fields=["owner", "supplier"]),
            models.Index(fields=["owner", "product", "supplier"]),
            models.Index(fields=["owner", "product", "is_preferred"]),
        ]
        ordering = ["product_id", "supplier_id"]
        verbose_name = "Supplier Product"
        verbose_name_plural = "Supplier Products"

    def __str__(self) -> str:
        return f"{self.supplier_id} -> {self.product_id} @ {self.price}"

    def save(self, *args, **kwargs):
        creating = self.pk is None
        old_price = None
        if not creating:
            old_price = (
                SupplierProduct.objects.filter(pk=self.pk)
                .values_list("price", flat=True)
                .first()
            )

        # Enforce single preferred supplier per (owner, product) within transaction
        if self.is_preferred:
            from django.db import transaction
            with transaction.atomic():
                SupplierProduct.objects.select_for_update().filter(
                    owner=self.owner,
                    product=self.product,
                    is_preferred=True
                ).exclude(pk=self.pk).update(is_preferred=False)
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

        if creating:
            return

        if old_price is None:
            return

        try:
            old_price_dec = Decimal(str(old_price))
            new_price_dec = Decimal(str(self.price))
        except Exception:
            return

        if old_price_dec == new_price_dec:
            return

        change_pct = Decimal("0.00")
        if old_price_dec and old_price_dec != Decimal("0.00"):
            try:
                change_pct = ((new_price_dec - old_price_dec) / old_price_dec) * Decimal("100")
            except Exception:
                change_pct = Decimal("0.00")

        updated_by = getattr(self, "_updated_by", None)
        SupplierPriceHistory.objects.create(
            owner=self.owner,
            supplier=self.supplier,
            product=self.product,
            old_price=old_price_dec,
            new_price=new_price_dec,
            change_pct=change_pct.quantize(Decimal("0.01")),
            updated_by=updated_by if getattr(updated_by, "pk", None) else None,
        )

        try:
            threshold = Decimal(str(getattr(self, "_alert_threshold_pct", "10.00") or "10.00"))
        except Exception:
            threshold = Decimal("10.00")

        if abs(change_pct) >= abs(threshold):
            SupplierPriceAlert.objects.create(
                owner=self.owner,
                supplier=self.supplier,
                product=self.product,
                old_price=old_price_dec,
                new_price=new_price_dec,
                change_pct=change_pct.quantize(Decimal("0.01")),
                direction=SupplierPriceAlert.Direction.UP if new_price_dec > old_price_dec else SupplierPriceAlert.Direction.DOWN,
                threshold_pct=abs(threshold),
            )


class SupplierProductPriceSlab(models.Model):
    """
    Tiered quantity-based pricing slabs for a SupplierProduct mapping.
    E.g.: 1-49 units @ ₹100, 50-99 units @ ₹90, 100+ units @ ₹80.
    """
    supplier_product = models.ForeignKey(
        SupplierProduct,
        on_delete=models.CASCADE,
        related_name="price_slabs",
    )
    min_quantity = models.PositiveIntegerField(default=1, verbose_name="Min Quantity")
    max_quantity = models.PositiveIntegerField(null=True, blank=True, verbose_name="Max Quantity (null for unbounded)")
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Tier Price")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["min_quantity"]
        verbose_name = "Supplier Price Slab"
        verbose_name_plural = "Supplier Price Slabs"

    def __str__(self) -> str:
        upper = self.max_quantity if self.max_quantity else "+"
        return f"{self.supplier_product_id}: {self.min_quantity}-{upper} @ {self.price}"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.min_quantity < 1:
            raise ValidationError("Minimum quantity must be at least 1.")
        if self.price <= Decimal("0.00"):
            raise ValidationError("Tier price must be strictly positive (> 0.00).")
        if self.max_quantity is not None and self.max_quantity < self.min_quantity:
            raise ValidationError("Max quantity must be greater than or equal to min quantity.")

        # Overlap validation against sibling slabs of the same SupplierProduct
        if self.supplier_product_id:
            siblings = SupplierProductPriceSlab.objects.filter(
                supplier_product_id=self.supplier_product_id
            )
            if self.pk:
                siblings = siblings.exclude(pk=self.pk)

            curr_min = self.min_quantity
            curr_max = self.max_quantity if self.max_quantity is not None else float("inf")

            for s in siblings:
                s_min = s.min_quantity
                s_max = s.max_quantity if s.max_quantity is not None else float("inf")

                # Check interval intersection: max(s_min, curr_min) <= min(s_max, curr_max)
                if max(s_min, curr_min) <= min(s_max, curr_max):
                    raise ValidationError(
                        f"Price slab range ({self.min_quantity}-{self.max_quantity or '+'}) overlaps with existing slab ({s.min_quantity}-{s.max_quantity or '+'})."
                    )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class SupplierPriceHistory(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_price_history",
    )
    supplier = models.ForeignKey("khataapp.Party", on_delete=models.CASCADE, related_name="price_history")
    product = models.ForeignKey("commerce.Product", on_delete=models.CASCADE, related_name="supplier_price_history")
    old_price = models.DecimalField(max_digits=12, decimal_places=2)
    new_price = models.DecimalField(max_digits=12, decimal_places=2)
    change_pct = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_price_updates",
    )
    updated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "product", "supplier"]),
            models.Index(fields=["owner", "supplier", "updated_at"]),
        ]
        ordering = ["-updated_at", "-id"]
        verbose_name = "Supplier Price History"
        verbose_name_plural = "Supplier Price History"

    def __str__(self) -> str:
        return f"{self.supplier_id} {self.product_id}: {self.old_price} -> {self.new_price}"


class SupplierRating(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_ratings",
    )
    supplier = models.ForeignKey("khataapp.Party", on_delete=models.CASCADE, related_name="ratings")
    rated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submitted_supplier_ratings",
    )
    delivery_speed = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    product_quality = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    pricing = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("owner", "supplier", "rated_by")
        indexes = [
            models.Index(fields=["owner", "supplier"]),
            models.Index(fields=["owner", "rated_by"]),
        ]
        ordering = ["-updated_at", "-id"]
        verbose_name = "Supplier Rating"
        verbose_name_plural = "Supplier Ratings"

    @property
    def average(self) -> Decimal:
        try:
            return (Decimal(self.delivery_speed) + Decimal(self.product_quality) + Decimal(self.pricing)) / Decimal("3")
        except Exception:
            return Decimal("0.00")

    def __str__(self) -> str:
        return f"{self.supplier_id} rated by {self.rated_by_id}: {self.average}"


class SupplierPriceAlert(models.Model):
    class Direction(models.TextChoices):
        UP = "up", "Increase"
        DOWN = "down", "Decrease"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_price_alerts",
    )
    supplier = models.ForeignKey("khataapp.Party", on_delete=models.CASCADE, related_name="price_alerts")
    product = models.ForeignKey("commerce.Product", on_delete=models.CASCADE, related_name="supplier_price_alerts")
    old_price = models.DecimalField(max_digits=12, decimal_places=2)
    new_price = models.DecimalField(max_digits=12, decimal_places=2)
    change_pct = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    direction = models.CharField(max_length=8, choices=Direction.choices, default=Direction.UP)
    threshold_pct = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("10.00"))
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "is_read", "created_at"]),
            models.Index(fields=["owner", "product", "created_at"]),
        ]
        ordering = ["is_read", "-created_at", "-id"]
        verbose_name = "Supplier Price Alert"
        verbose_name_plural = "Supplier Price Alerts"

    def __str__(self) -> str:
        return f"Alert {self.product_id} {self.direction} {self.change_pct}%"


class InvoiceSource(models.Model):
    """
    Centralized capture record for supplier invoice inputs (OCR/WhatsApp/Email/etc).
    """

    class SourceType(models.TextChoices):
        OCR_SCAN = "ocr_scan", "OCR Scan"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"
        PORTAL = "portal", "Supplier Portal"
        VOICE = "voice", "Voice"
        EXCEL = "excel", "Excel"
        PDF = "pdf", "PDF"
        API = "api", "Supplier ERP/API"
        MANUAL = "manual", "Manual Upload"

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        EXTRACTED = "extracted", "Extracted"
        DRAFTED = "drafted", "Draft Created"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="invoice_sources",
        db_index=True,
    )
    source_type = models.CharField(max_length=20, choices=SourceType.choices, db_index=True)
    external_id = models.CharField(max_length=120, blank=True, default="", db_index=True)
    file = models.FileField(upload_to="invoice_sources/", blank=True, null=True)
    content_type = models.CharField(max_length=120, blank=True, default="")
    extracted_text = models.TextField(blank=True, default="")
    raw_payload = models.JSONField(default=dict, blank=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEIVED, db_index=True)
    error = models.TextField(blank=True, default="")

    # Linkage to downstream objects (kept generic to avoid tight coupling).
    reference_type = models.CharField(max_length=100, blank=True, default="", db_index=True)
    reference_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "invoice_sources"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "created_at"], name="invsrc_owner_dt_idx"),
            models.Index(fields=["owner", "source_type", "created_at"], name="invsrc_owner_tp_dt_idx"),
            models.Index(fields=["owner", "status", "created_at"], name="invsrc_owner_st_dt_idx"),
        ]

    def __str__(self) -> str:
        return f"InvoiceSource #{self.id} ({self.source_type}/{self.status})"


class SupplierTemplate(models.Model):
    """
    Stores learned invoice parsing hints per supplier (template learning).
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_templates",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.CASCADE,
        related_name="invoice_templates",
        db_index=True,
    )
    version = models.PositiveIntegerField(default=1)
    template = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    last_used_at = models.DateTimeField(blank=True, null=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "supplier_templates"
        ordering = ["supplier_id", "-is_active", "-updated_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "supplier", "is_active"], name="suptpl_owner_sup_idx"),
            models.Index(fields=["owner", "is_active", "updated_at"], name="suptpl_owner_act_idx"),
        ]

    def __str__(self) -> str:
        return f"SupplierTemplate {self.supplier_id} v{self.version} (active={self.is_active})"


class ProductUnit(models.Model):
    """
    Unit normalization rules per product.

    Example:
      product.unit = "kg" (base)
      ProductUnit(unit_name="bag", multiplier=50)  => 1 bag = 50 kg
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="product_units",
        db_index=True,
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="unit_conversions",
        db_index=True,
    )
    unit_name = models.CharField(max_length=50, db_index=True)
    multiplier = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("1.000000"))
    synonyms = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "product_units"
        ordering = ["product_id", "unit_name", "-is_active", "-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "product", "unit_name"], name="uniq_owner_product_unit"),
        ]
        indexes = [
            models.Index(fields=["owner", "product"], name="prunit_owner_prod_idx"),
            models.Index(fields=["owner", "unit_name"], name="prunit_owner_unit_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.product_id} {self.unit_name} x{self.multiplier}"


class SupplierProductAlias(models.Model):
    """
    Self-learning mapping from supplier invoice raw names to internal products.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_product_aliases",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.CASCADE,
        related_name="product_aliases",
        db_index=True,
    )
    raw_name = models.CharField(max_length=200, db_index=True)
    normalized_name = models.CharField(max_length=220, db_index=True, blank=True, default="")
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="supplier_aliases",
        db_index=True,
    )
    confidence = models.DecimalField(max_digits=6, decimal_places=3, default=Decimal("1.000"))
    times_used = models.PositiveIntegerField(default=0)
    last_used_at = models.DateTimeField(blank=True, null=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "supplier_product_aliases"
        ordering = ["supplier_id", "normalized_name", "-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "supplier", "normalized_name"], name="uniq_owner_supplier_alias"),
        ]
        indexes = [
            models.Index(fields=["owner", "supplier"], name="spalias_owner_sup_idx"),
            models.Index(fields=["owner", "normalized_name"], name="spalias_owner_nm_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self.normalized_name:
            self.normalized_name = (self.raw_name or "").strip().lower()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.supplier_id}: {self.raw_name} -> {self.product_id}"


class PurchaseDraft(models.Model):
    """
    Standardized purchase draft object used by the robotic purchase pipeline.
    """

    class Status(models.TextChoices):
        CAPTURED = "captured", "Captured"
        EXTRACTED = "extracted", "Extracted"
        MATCHED = "matched", "Matched"
        VALIDATED = "validated", "Validated"
        READY = "ready", "Ready"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        POSTED = "posted", "Posted"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="purchase_drafts",
        db_index=True,
    )
    source = models.ForeignKey(
        InvoiceSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_drafts",
    )

    supplier_name = models.CharField(max_length=200, blank=True, default="")
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_drafts",
        db_index=True,
    )
    invoice_number = models.CharField(max_length=80, blank=True, default="", db_index=True)
    invoice_date = models.DateField(blank=True, null=True, db_index=True)

    currency = models.CharField(max_length=10, blank=True, default="INR")
    subtotal_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), db_index=True)
    gst_rate = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))

    confidence = models.DecimalField(max_digits=6, decimal_places=3, default=Decimal("0.000"), db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CAPTURED, db_index=True)
    validation_warnings = models.JSONField(default=list, blank=True)
    error = models.TextField(blank=True, default="")

    auto_approved = models.BooleanField(default=False, db_index=True)
    created_order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="automation_purchase_drafts",
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchase_drafts"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "status", "created_at"], name="pdraft_owner_st_dt_idx"),
            models.Index(fields=["owner", "supplier", "created_at"], name="pdraft_owner_sup_dt_idx"),
            models.Index(fields=["owner", "invoice_number"], name="pdraft_owner_invno_idx"),
        ]

    def __str__(self) -> str:
        return f"PurchaseDraft #{self.id} ({self.status})"

    def recompute_totals(self, *, save: bool = True) -> None:
        subtotal = Decimal("0.00")
        tax = Decimal("0.00")
        total = Decimal("0.00")
        for it in self.items.all():
            try:
                line = (it.amount or Decimal("0.00"))
            except Exception:
                line = Decimal("0.00")
            subtotal += line
        # Tax amount is optional (many drafts store inclusive totals only).
        if self.tax_amount and self.tax_amount > 0:
            tax = self.tax_amount
        total = subtotal + tax
        self.subtotal_amount = subtotal.quantize(Decimal("0.01"))
        self.total_amount = total.quantize(Decimal("0.01"))
        if save:
            self.save(update_fields=["subtotal_amount", "total_amount", "updated_at"])


class PurchaseDraftItem(models.Model):
    draft = models.ForeignKey(PurchaseDraft, on_delete=models.CASCADE, related_name="items", db_index=True)
    line_no = models.PositiveIntegerField(default=1)

    raw_name = models.CharField(max_length=200, blank=True, default="")
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0.000"))
    unit = models.CharField(max_length=30, blank=True, default="")
    rate = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    gst_rate = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))

    normalized_quantity = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal("0.000000"))
    normalized_unit = models.CharField(max_length=30, blank=True, default="")

    matched_product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_draft_items",
        db_index=True,
    )
    match_confidence = models.DecimalField(max_digits=6, decimal_places=3, default=Decimal("0.000"), db_index=True)
    match_method = models.CharField(max_length=30, blank=True, default="")
    requires_review = models.BooleanField(default=False, db_index=True)
    notes = models.CharField(max_length=240, blank=True, default="")

    class Meta:
        db_table = "purchase_draft_items"
        ordering = ["draft_id", "line_no", "id"]
        indexes = [
            models.Index(fields=["draft", "requires_review"], name="pdi_draft_review_idx"),
            models.Index(fields=["draft", "matched_product"], name="pdi_draft_prod_idx"),
        ]

    def __str__(self) -> str:
        return f"DraftItem #{self.id} ({self.raw_name})"


class PurchaseInvoice(models.Model):
    """
    Optional automation-layer purchase invoice table.

    This does NOT replace existing billing/commerce workflows.
    It tracks invoices processed by the AR-CSSPS engine and links to the created
    commerce.Order/Invoice records.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        DUPLICATE = "duplicate", "Duplicate"
        POSTED = "posted", "Posted"
        FAILED = "failed", "Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="purchase_invoices",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.CASCADE,
        related_name="purchase_invoices",
        db_index=True,
    )
    invoice_number = models.CharField(max_length=80, blank=True, default="", db_index=True)
    invoice_date = models.DateField(blank=True, null=True, db_index=True)
    invoice_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), db_index=True)
    source = models.ForeignKey(
        InvoiceSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_invoices",
    )
    draft = models.ForeignKey(
        PurchaseDraft,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_invoices",
    )
    order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_invoice_records",
        db_index=True,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "purchase_invoices"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "supplier", "invoice_number"], name="purchinv_owner_sup_no_idx"),
            models.Index(fields=["owner", "status", "created_at"], name="purchinv_owner_st_dt_idx"),
        ]

    def __str__(self) -> str:
        return f"PurchaseInvoice #{self.id} {self.invoice_number}"


class PurchaseItem(models.Model):
    purchase_invoice = models.ForeignKey(PurchaseInvoice, on_delete=models.CASCADE, related_name="items", db_index=True)
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_items",
        db_index=True,
    )
    raw_name = models.CharField(max_length=200, blank=True, default="")
    qty = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("0.000"))
    unit = models.CharField(max_length=30, blank=True, default="")
    rate = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    gst_rate = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "purchase_items"
        ordering = ["purchase_invoice_id", "id"]
        indexes = [
            models.Index(fields=["purchase_invoice", "product"], name="purchit_inv_prod_idx"),
        ]

    def __str__(self) -> str:
        return f"PurchaseItem #{self.id}"


class AITrainingLog(models.Model):
    """
    Self-learning log of user corrections and automation decisions.
    """

    class EventType(models.TextChoices):
        PRODUCT_MATCH = "product_match", "Product Match"
        PRODUCT_MATCH_CORRECTION = "product_match_correction", "Product Match Correction"
        UNIT_CONVERSION_EDIT = "unit_conversion_edit", "Unit Conversion Edit"
        SUPPLIER_TEMPLATE_UPDATE = "supplier_template_update", "Supplier Template Update"
        DRAFT_APPROVED = "draft_approved", "Draft Approved"
        DRAFT_REJECTED = "draft_rejected", "Draft Rejected"
        AUTO_APPROVED = "auto_approved", "Auto Approved"
        VALIDATION_WARNING = "validation_warning", "Validation Warning"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_training_logs",
        db_index=True,
    )
    event_type = models.CharField(max_length=40, choices=EventType.choices, db_index=True)
    reference_type = models.CharField(max_length=100, blank=True, default="", db_index=True)
    reference_id = models.PositiveBigIntegerField(null=True, blank=True, db_index=True)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "ai_training_logs"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "event_type", "created_at"], name="ailog_owner_tp_dt_idx"),
            models.Index(fields=["reference_type", "reference_id"], name="ailog_ref_idx"),
        ]

    def __str__(self) -> str:
        return f"AITrainingLog #{self.id} ({self.event_type})"


class SupplierAPIConnection(models.Model):
    """
    Prepared infrastructure for future Supplier ERP/API integration.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        DISABLED = "disabled", "Disabled"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_api_connections",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.CASCADE,
        related_name="api_connections",
        db_index=True,
    )
    name = models.CharField(max_length=120, blank=True, default="")
    token = models.CharField(max_length=64, unique=True, db_index=True, blank=True, default="")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    config = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "supplier_api_connections"
        ordering = ["supplier_id", "-updated_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "supplier"], name="sapiconn_owner_sup_idx"),
            models.Index(fields=["owner", "status"], name="sapiconn_owner_st_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = uuid.uuid4().hex
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"SupplierAPIConnection #{self.id} ({self.status})"


# ==============================================================================
# STEP 4: ENTERPRISE RFQ, SUPPLIER QUOTATION, & APPROVAL WORKFLOW MODELS
# ==============================================================================

class ProcurementRFQ(models.Model):
    """
    Request for Quotation (RFQ) issued to one or more prospective suppliers.
    Connects optional originating PurchaseDraft to multiple SupplierQuotations.
    """
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        PARTIALLY_RESPONDED = "partially_responded", "Partially Responded"
        CLOSED = "closed", "Closed"
        CANCELLED = "cancelled", "Cancelled"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="procurement_rfqs",
        db_index=True,
    )
    rfq_number = models.CharField(max_length=40, unique=True, db_index=True)
    title = models.CharField(max_length=200, blank=True, default="")
    purchase_draft = models.ForeignKey(
        PurchaseDraft,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rfqs",
    )
    invited_suppliers = models.ManyToManyField(
        "khataapp.Party",
        related_name="procurement_rfqs",
        blank=True,
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="procurement_rfqs",
    )
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    issue_date = models.DateField(default=timezone.localdate, db_index=True)
    deadline_date = models.DateField(null=True, blank=True, db_index=True)
    terms_and_conditions = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_rfqs"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["owner", "status"], name="rfq_owner_status_idx"),
            models.Index(fields=["owner", "rfq_number"], name="rfq_owner_num_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.rfq_number} ({self.status})"


class ProcurementRFQItem(models.Model):
    """
    Individual product line requested within an RFQ.
    """
    rfq = models.ForeignKey(
        ProcurementRFQ,
        on_delete=models.CASCADE,
        related_name="items",
        db_index=True,
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.PROTECT,
        related_name="rfq_items",
        db_index=True,
    )
    target_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1.000"))
    unit = models.CharField(max_length=30, blank=True, default="Units")
    target_rate = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    specifications = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "procurement_rfq_items"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.product.name} x {self.target_quantity} ({self.rfq.rfq_number})"


class SupplierQuotation(models.Model):
    """
    Supplier's commercial quotation response submitted for an RFQ.
    """
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        EVALUATED = "evaluated", "Evaluated"
        SELECTED = "selected", "Selected"
        REJECTED = "rejected", "Rejected"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_quotations",
        db_index=True,
    )
    rfq = models.ForeignKey(
        ProcurementRFQ,
        on_delete=models.CASCADE,
        related_name="quotations",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.CASCADE,
        related_name="procurement_quotations",
        db_index=True,
    )
    quotation_reference = models.CharField(max_length=60, blank=True, default="", db_index=True)
    quotation_date = models.DateField(default=timezone.localdate)
    valid_till = models.DateField(null=True, blank=True)
    delivery_lead_days = models.PositiveIntegerField(default=7)
    payment_terms = models.CharField(max_length=120, blank=True, default="")
    freight_charges = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    subtotal_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    selection_reason = models.TextField(blank=True, default="")
    remarks = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_supplier_quotations"
        ordering = ["total_amount", "delivery_lead_days", "-id"]
        indexes = [
            models.Index(fields=["owner", "rfq", "supplier"], name="quot_owner_rfq_sup_idx"),
            models.Index(fields=["owner", "status"], name="quot_owner_status_idx"),
        ]

    def recalculate_totals(self, save=True):
        subtotal = Decimal("0.00")
        tax = Decimal("0.00")
        for it in self.items.all():
            subtotal += it.line_subtotal
            tax += it.line_tax
        self.subtotal_amount = subtotal
        self.tax_amount = tax
        self.total_amount = subtotal + tax + (self.freight_charges or Decimal("0.00"))
        if save:
            self.save(update_fields=["subtotal_amount", "tax_amount", "total_amount", "updated_at"])

    def __str__(self) -> str:
        return f"Quote from {self.supplier.name} for {self.rfq.rfq_number} (₹{self.total_amount})"


class SupplierQuotationItem(models.Model):
    """
    Individual quoted item line by a supplier.
    """
    quotation = models.ForeignKey(
        SupplierQuotation,
        on_delete=models.CASCADE,
        related_name="items",
        db_index=True,
    )
    rfq_item = models.ForeignKey(
        ProcurementRFQItem,
        on_delete=models.CASCADE,
        related_name="quotation_lines",
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.PROTECT,
        related_name="supplier_quoted_items",
    )
    quoted_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1.000"))
    unit_price = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_percent = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    moq = models.PositiveIntegerField(default=1)
    delivery_lead_days = models.PositiveIntegerField(default=7)
    remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "procurement_supplier_quotation_items"
        ordering = ["id"]

    @property
    def line_subtotal(self) -> Decimal:
        raw = self.quoted_quantity * self.unit_price
        return max(raw - self.discount_amount, Decimal("0.00"))

    @property
    def line_tax(self) -> Decimal:
        return (self.line_subtotal * (self.tax_percent / Decimal("100.00"))).quantize(Decimal("0.01"))

    @property
    def line_total(self) -> Decimal:
        return self.line_subtotal + self.line_tax


class ProcurementApproval(models.Model):
    """
    Formal approval record capturing Segregation-of-Duties (SoD) decisions.
    Governs transition of evaluated quotes and manual POs to Issued Purchase Orders.
    """
    class Decision(models.TextChoices):
        PENDING = "pending", "Pending Approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        RETURNED = "returned", "Returned for Revision"

    class DocumentType(models.TextChoices):
        COMPARATIVE_STATEMENT = "comparative_statement", "Comparative Statement"
        PURCHASE_ORDER = "purchase_order", "Purchase Order"
        PURCHASE_REQUISITION = "purchase_requisition", "Purchase Requisition"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="procurement_approvals",
        db_index=True,
    )
    document_type = models.CharField(max_length=30, choices=DocumentType.choices, db_index=True)
    rfq = models.ForeignKey(
        ProcurementRFQ,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="approvals",
    )
    selected_quotation = models.ForeignKey(
        SupplierQuotation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approvals",
    )
    order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="procurement_approvals",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_procurement_approvals",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acted_procurement_approvals",
    )
    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        default=Decision.PENDING,
        db_index=True,
    )
    decision_timestamp = models.DateTimeField(null=True, blank=True)
    commercial_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    approval_threshold = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    justification_for_selection = models.TextField(blank=True, default="")
    remarks = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "procurement_approvals"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["owner", "decision"], name="pappr_owner_dec_idx"),
            models.Index(fields=["owner", "document_type"], name="pappr_owner_dt_idx"),
        ]

    def __str__(self) -> str:
        return f"Approval #{self.id} for {self.document_type} ({self.decision})"


# ==============================================================================
# STEP 5: ENTERPRISE GOODS RECEIPT NOTE (GRN), BATCH/LOT & THREE-WAY MATCHING
# ==============================================================================

class GoodsReceiptNote(models.Model):
    """
    Authoritative Goods Receipt Note (GRN) capturing physical delivery against an approved Purchase Order.
    Tracks delivery challan, transporter, receiving employee, inspection, and multi-stage lifecycle.
    """
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        INSPECTED = "inspected", "Inspected"
        ACCEPTED = "accepted", "Accepted"
        PARTIALLY_ACCEPTED = "partially_accepted", "Partially Accepted"
        HOLD = "hold", "Quality Hold"
        REJECTED = "rejected", "Rejected"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="goods_receipt_notes",
        db_index=True,
    )
    grn_number = models.CharField(max_length=40, unique=True, db_index=True)
    purchase_order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.PROTECT,
        related_name="goods_receipt_notes",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.PROTECT,
        related_name="goods_receipt_notes",
        db_index=True,
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.PROTECT,
        related_name="goods_receipt_notes",
        db_index=True,
    )
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    challan_number = models.CharField(max_length=100, blank=True, default="", db_index=True)
    challan_date = models.DateField(null=True, blank=True)
    received_date = models.DateField(default=timezone.localdate, db_index=True)
    transporter_name = models.CharField(max_length=150, blank=True, default="")
    vehicle_number = models.CharField(max_length=50, blank=True, default="")
    lr_number = models.CharField(max_length=100, blank=True, default="", help_text="Lorry Receipt / Consignment No")
    receiving_employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grn_received_by",
    )
    inspection_employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grn_inspected_by",
    )
    inspection_notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")
    supporting_document = models.FileField(upload_to="grn_documents/%Y/%m/", null=True, blank=True)
    is_stock_posted = models.BooleanField(default=False, db_index=True)
    stock_posted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_goods_receipt_notes"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["owner", "status"], name="grn_owner_status_idx"),
            models.Index(fields=["owner", "purchase_order"], name="grn_owner_po_idx"),
            models.Index(fields=["owner", "supplier"], name="grn_owner_sup_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.grn_number} - {self.supplier.name} ({self.status})"


class GoodsReceiptItem(models.Model):
    """
    Line item for GoodsReceiptNote.
    Tracks quantities: ordered, previously received, currently received, accepted, rejected, damaged, short.
    """
    grn = models.ForeignKey(
        GoodsReceiptNote,
        on_delete=models.CASCADE,
        related_name="items",
    )
    po_item = models.ForeignKey(
        "commerce.OrderItem",
        on_delete=models.PROTECT,
        related_name="grn_receipt_items",
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.PROTECT,
        related_name="grn_items",
    )
    ordered_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    previously_received_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    received_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    accepted_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    rejected_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    damaged_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    short_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    hold_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"), help_text="Quarantined/Hold quantity")
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    remarks = models.CharField(max_length=255, blank=True, default="")
    batch_number = models.CharField(max_length=100, blank=True, default="")
    manufacturing_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "procurement_goods_receipt_items"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.grn.grn_number} - {self.product.name} (Rcv: {self.received_quantity}, Acc: {self.accepted_quantity})"


class ProductBatch(models.Model):
    """
    Authoritative Product Batch / Lot tracking entity.
    Provides complete FEFO/FIFO inventory tracking, manufacturing and expiry dates,
    warehouse isolation, received and available quantities, unit valuation, and document provenance.
    """
    class BatchStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        QUARANTINE = "quarantine", "Quarantine"
        EXPIRED = "expired", "Expired"
        CONSUMED = "consumed", "Consumed"
        RECALLED = "recalled", "Recalled"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="product_batches",
        db_index=True,
    )
    batch_code = models.CharField(max_length=60, unique=True, db_index=True)
    batch_number = models.CharField(max_length=100, db_index=True)
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.PROTECT,
        related_name="batches",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplied_batches",
        db_index=True,
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.PROTECT,
        related_name="batches",
        db_index=True,
    )
    grn = models.ForeignKey(
        GoodsReceiptNote,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches",
    )
    purchase_order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches",
    )
    manufacturing_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    received_date = models.DateField(default=timezone.localdate, db_index=True)
    received_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    accepted_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    rejected_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    available_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"), db_index=True)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(
        max_length=20,
        choices=BatchStatus.choices,
        default=BatchStatus.ACTIVE,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_product_batches"
        ordering = ["expiry_date", "received_date", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "product", "batch_number", "warehouse"],
                name="unique_owner_product_batch_warehouse",
            )
        ]
        indexes = [
            models.Index(fields=["owner", "product", "status"], name="batch_owner_prod_stat_idx"),
            models.Index(fields=["owner", "expiry_date"], name="batch_owner_exp_idx"),
        ]

    def __str__(self) -> str:
        return f"Batch {self.batch_number} - {self.product.name} (Avail: {self.available_quantity})"

    @property
    def is_expired(self) -> bool:
        if self.expiry_date:
            return self.expiry_date < timezone.localdate()
        return False


class ThreeWayMatch(models.Model):
    """
    Authoritative Three-Way Matching record reconciling Purchase Order vs Goods Receipt Note vs Supplier Invoice.
    Compares ordered vs received vs invoiced quantities, prices, taxes, and freight.
    Controls financial posting authorization.
    """
    class MatchStatus(models.TextChoices):
        MATCHED = "matched", "Matched"
        PARTIALLY_MATCHED = "partially_matched", "Partially Matched"
        QUANTITY_MISMATCH = "quantity_mismatch", "Quantity Mismatch"
        PRICE_MISMATCH = "price_mismatch", "Price Mismatch"
        TAX_MISMATCH = "tax_mismatch", "Tax Mismatch"
        DUPLICATE_INVOICE = "duplicate_invoice", "Duplicate Invoice"
        OVER_INVOICED = "over_invoiced", "Over Invoiced"
        OVER_RECEIVED = "over_received", "Over Received"
        PENDING_GRN = "pending_grn", "Pending GRN"
        REQUIRES_APPROVAL = "requires_approval", "Requires Approval"
        REJECTED = "rejected", "Rejected"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="three_way_matches",
        db_index=True,
    )
    match_code = models.CharField(max_length=40, unique=True, db_index=True)
    purchase_order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.PROTECT,
        related_name="three_way_matches",
        db_index=True,
    )
    goods_receipt_note = models.ForeignKey(
        GoodsReceiptNote,
        on_delete=models.PROTECT,
        related_name="three_way_matches",
        db_index=True,
    )
    supplier_invoice = models.ForeignKey(
        PurchaseInvoice,
        on_delete=models.PROTECT,
        related_name="three_way_matches",
        db_index=True,
    )
    supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.PROTECT,
        related_name="three_way_matches",
        db_index=True,
    )
    status = models.CharField(
        max_length=30,
        choices=MatchStatus.choices,
        default=MatchStatus.PENDING_GRN,
        db_index=True,
    )
    po_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    grn_landed_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    invoice_total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    price_variance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    quantity_variance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_variance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    net_variance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))

    # Exception approval workflow
    exception_notes = models.TextField(blank=True, default="")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_three_way_matches",
    )
    resolution_notes = models.TextField(blank=True, default="")
    is_exception_approved = models.BooleanField(default=False, db_index=True)
    exception_approved_at = models.DateTimeField(null=True, blank=True)

    # Financial Posting authorization
    is_posted = models.BooleanField(default=False, db_index=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posted_three_way_matches",
    )
    ledger_transaction = models.ForeignKey(
        "ledger.LedgerTransaction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="three_way_matches",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_three_way_matches"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["owner", "status"], name="twm_owner_stat_idx"),
            models.Index(fields=["owner", "is_posted"], name="twm_owner_posted_idx"),
            models.Index(fields=["owner", "supplier"], name="twm_owner_sup_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.match_code} - PO #{self.purchase_order_id} / Inv #{self.supplier_invoice.invoice_number} ({self.status})"


class MatchDiscrepancy(models.Model):
    """
    Granular line-level discrepancy captured during 3-way matching.
    """
    class DiscrepancyType(models.TextChoices):
        QUANTITY = "quantity", "Quantity Variance"
        PRICE = "price", "Unit Price Variance"
        TAX_RATE = "tax_rate", "Tax Rate Variance"
        FREIGHT = "freight", "Freight / Extra Charges Variance"
        TERMS = "terms", "Commercial Terms Variance"

    match = models.ForeignKey(
        ThreeWayMatch,
        on_delete=models.CASCADE,
        related_name="discrepancies",
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="match_discrepancies",
    )
    discrepancy_type = models.CharField(max_length=20, choices=DiscrepancyType.choices, db_index=True)
    expected_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    actual_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    variance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    remarks = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "procurement_match_discrepancies"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.match.match_code} - {self.discrepancy_type}: Exp {self.expected_value} vs Act {self.actual_value}"


class StockReorderRule(models.Model):
    """
    Step 5: Smart Stock Reorder Rule Model.
    Configurable reorder policies at Product, Warehouse, Category, and Tenant levels
    with hierarchical inheritance precedence.
    """
    class ReviewFrequency(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="stock_reorder_rules",
        db_index=True,
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reorder_rules",
        db_index=True,
    )
    category = models.ForeignKey(
        "commerce.Category",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reorder_rules",
        db_index=True,
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reorder_rules",
        db_index=True,
    )

    # Thresholds
    min_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"), verbose_name="Minimum Stock Level")
    max_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("100.00"), verbose_name="Maximum Stock Level")
    safety_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("10.00"), verbose_name="Safety Stock")
    reorder_point = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Manual Reorder Point Override")

    # Commercial & Supply parameters
    preferred_supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="preferred_reorder_rules",
    )
    alternative_suppliers = models.ManyToManyField(
        "khataapp.Party",
        blank=True,
        related_name="alternative_reorder_rules",
    )
    supplier_lead_time_days = models.PositiveIntegerField(default=7, verbose_name="Supplier Lead Time (Days)")
    moq = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("1.00"), verbose_name="Minimum Order Quantity (MOQ)")
    reorder_multiple = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("1.00"), verbose_name="Reorder Multiple / Pack Size")
    demand_period_days = models.PositiveIntegerField(
        default=30,
        choices=[(7, "7 Days"), (15, "15 Days"), (30, "30 Days"), (60, "60 Days"), (90, "90 Days")],
        verbose_name="Sales Velocity Demand Window (Days)"
    )
    review_frequency = models.CharField(
        max_length=20,
        choices=ReviewFrequency.choices,
        default=ReviewFrequency.WEEKLY,
        verbose_name="Review Frequency"
    )

    # Status, Priority, Dates
    is_active = models.BooleanField(default=True, db_index=True)
    effective_date = models.DateField(default=timezone.now, verbose_name="Effective Date")
    priority = models.IntegerField(default=10, help_text="Priority for custom override resolution (higher wins)")

    # Audit tracking
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_reorder_rules",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_reorder_rules",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_stock_reorder_rules"
        ordering = ["-priority", "-created_at"]
        indexes = [
            models.Index(fields=["owner", "product", "warehouse"], name="srr_owner_prod_wh_idx"),
            models.Index(fields=["owner", "category", "warehouse"], name="srr_owner_cat_wh_idx"),
            models.Index(fields=["owner", "is_active"], name="srr_owner_active_idx"),
        ]

    def __str__(self) -> str:
        target = self.product.name if self.product else (f"Category: {self.category.name}" if self.category else "Global Tenant Default")
        wh = f" @ {self.warehouse.name}" if self.warehouse else " @ All Warehouses"
        return f"ReorderRule #{self.id}: {target}{wh} (Min: {self.min_stock}, Max: {self.max_stock})"


class ReplenishmentProposal(models.Model):
    """
    Step 6: Real-Time Replenishment Proposal Model.
    Tracks actionable replenishment requirements triggered by inventory events
    and Step 5 calculation breaches.
    """
    class ProposalStatus(models.TextChoices):
        DETECTED = "DETECTED", "Detected"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending Review"
        READY_FOR_ACTION = "READY_FOR_ACTION", "Ready for Action"
        ON_HOLD = "ON_HOLD", "On Hold"
        RESOLVED = "RESOLVED", "Resolved"
        DISMISSED = "DISMISSED", "Dismissed"
        EXPIRED = "EXPIRED", "Expired"

    class TriggerCondition(models.TextChoices):
        REORDER_POINT_BREACHED = "ROP_BREACHED", "Reorder Point Breached"
        CRITICAL_SAFETY_BREACHED = "CRITICAL_SAFETY", "Critical Safety Stock Breached"
        OUT_OF_STOCK = "OUT_OF_STOCK", "Out of Stock"
        DEMAND_SPIKE = "DEMAND_SPIKE", "Surge Demand Spike Detected"
        SUPPLIER_DELIVERY_DELAY = "DELIVERY_DELAY", "Supplier Delivery Delay Impact"
        INCOMING_STOCK_CANCELLATION = "PO_CANCELLED", "Incoming PO / Delivery Cancelled"
        RESERVATION_IMPACT = "RESERVATION_IMPACT", "Sales Order Commitments / Reservation Deficit"
        RULE_CHANGE = "RULE_CHANGE", "Reorder Policy Threshold Modified"
        MANUAL_TRIGGER = "MANUAL", "Manual Replenishment Evaluation"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="replenishment_proposals",
        db_index=True,
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="replenishment_proposals",
        db_index=True,
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replenishment_proposals",
        db_index=True,
    )
    rule = models.ForeignKey(
        StockReorderRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="proposals",
    )

    proposal_code = models.CharField(max_length=50, unique=True, db_index=True)
    status = models.CharField(
        max_length=30,
        choices=ProposalStatus.choices,
        default=ProposalStatus.DETECTED,
        db_index=True,
    )
    trigger_condition = models.CharField(
        max_length=30,
        choices=TriggerCondition.choices,
        default=TriggerCondition.REORDER_POINT_BREACHED,
        db_index=True,
    )
    trigger_reason = models.TextField(blank=True, default="")

    # Snapshot of inventory metrics at evaluation
    physical_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    reserved_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    incoming_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    effective_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    reorder_point = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    safety_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    max_stock = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    # Suggested Replenishment Order
    suggested_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    preferred_supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_replenishment_proposals",
    )
    estimated_unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    estimated_total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    estimated_lead_time_days = models.PositiveIntegerField(default=7)

    # Resolution & Audit
    source_event = models.CharField(max_length=100, blank=True, default="stock_change")
    is_active = models.BooleanField(default=True, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_replenishment_proposals",
    )
    resolution_notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_replenishment_proposals"
        ordering = ["-updated_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "status"], name="prp_owner_status_idx"),
            models.Index(fields=["owner", "product", "warehouse"], name="prp_owner_prod_wh_idx"),
            models.Index(fields=["owner", "is_active"], name="prp_owner_active_idx"),
        ]

    def __str__(self) -> str:
        wh = f" @ {self.warehouse.name}" if self.warehouse else ""
        return f"{self.proposal_code}: {self.product.name}{wh} (Qty: {self.suggested_quantity}, Status: {self.status})"


class ReplenishmentActivityLog(models.Model):
    """
    Step 6: Real-Time Audit Log & Dashboard Activity Feed for inventory threshold breaches,
    proposal updates, and resolution events.
    """
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="replenishment_activity_logs",
        db_index=True,
    )
    proposal = models.ForeignKey(
        ReplenishmentProposal,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="replenishment_activity_logs",
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replenishment_activity_logs",
    )
    event_type = models.CharField(max_length=50, db_index=True)
    severity = models.CharField(
        max_length=20,
        choices=[("INFO", "Info"), ("WARNING", "Warning"), ("CRITICAL", "Critical")],
        default="INFO",
    )
    quantity_impact = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "procurement_replenishment_activity_logs"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "created_at"], name="ral_owner_created_idx"),
            models.Index(fields=["owner", "event_type"], name="ral_owner_event_idx"),
        ]

    def __str__(self) -> str:
        return f"[{self.severity}] {self.event_type} - {self.product.name} ({self.created_at.strftime('%H:%M:%S')})"


class SupplierComparisonSnapshot(models.Model):
    """
    Step 7: Multi-Supplier Rate Comparison Snapshot & Audit History.
    Captures an immutable snapshot of compared suppliers, quotes, MOQ adjustments,
    landed costs, and rankings at the moment comparison is performed.
    """
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="supplier_comparison_snapshots",
        db_index=True,
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="comparison_snapshots",
        db_index=True,
    )
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_comparison_snapshots",
        db_index=True,
    )
    replenishment_proposal = models.ForeignKey(
        ReplenishmentProposal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="comparison_snapshots",
    )
    snapshot_code = models.CharField(max_length=60, unique=True, db_index=True)
    requested_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1.000"))
    benchmark_unit_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    best_price_supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="best_price_snapshots",
    )
    fastest_supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fastest_snapshots",
    )
    recommended_supplier = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recommended_snapshots",
    )
    compared_count = models.PositiveIntegerField(default=0)
    eligible_count = models.PositiveIntegerField(default=0)
    excluded_count = models.PositiveIntegerField(default=0)
    potential_savings_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    potential_savings_pct = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("0.00"))
    comparison_data = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_comparison_snapshots",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "procurement_supplier_comparison_snapshots"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "product", "created_at"], name="sc_snap_owner_prod_idx"),
            models.Index(fields=["owner", "created_at"], name="sc_snap_owner_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.snapshot_code}: {self.product.name} ({self.compared_count} suppliers @ {self.created_at.strftime('%Y-%m-%d')})"


# ==============================================================================
# STEP 8: ENTERPRISE PURCHASE REQUISITION & MULTI-LEVEL APPROVAL
# ==============================================================================

class PurchaseRequisition(models.Model):
    """
    Authoritative Purchase Requisition (PR) document for enterprise purchasing authorization.
    Tracks internal requirements, business justification, multi-level sequential approvals,
    and bridges directly with Step 6 Replenishment Proposals & Step 7 Supplier Comparison Snapshots.
    Does NOT mutate inventory or financial ledgers.
    """
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        PENDING_APPROVAL = "pending_approval", "Pending Approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        RETURNED = "returned", "Returned for Revision"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent / Critical"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="purchase_requisitions",
        db_index=True,
    )
    requisition_number = models.CharField(max_length=64, unique=True, db_index=True)
    title = models.CharField(max_length=255)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requisitions_requested",
    )
    department = models.CharField(max_length=100, blank=True, default="General")
    target_warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_requisitions",
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    required_by_date = models.DateField(null=True, blank=True)
    business_justification = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    estimated_total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    currency = models.CharField(max_length=10, default="INR")

    source_proposal = models.ForeignKey(
        ReplenishmentProposal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requisitions",
    )
    comparison_snapshot = models.ForeignKey(
        SupplierComparisonSnapshot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requisitions",
    )

    current_approval_level = models.PositiveIntegerField(default=1)
    total_approval_levels = models.PositiveIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "procurement_purchase_requisitions"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["owner", "status"], name="pr_owner_status_idx"),
            models.Index(fields=["owner", "created_at"], name="pr_owner_created_idx"),
            models.Index(fields=["owner", "requested_by"], name="pr_owner_req_by_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.requisition_number} - {self.title} ({self.status})"

    def recalculate_estimated_total(self) -> Decimal:
        total = sum((item.estimated_total_cost for item in self.items.all()), Decimal("0.00"))
        self.estimated_total_amount = total
        self.save(update_fields=["estimated_total_amount", "updated_at"])
        return total


class PurchaseRequisitionItem(models.Model):
    """
    Individual product line in a Purchase Requisition.
    Maintains requested quantity, warehouse, estimated cost, and links to source replenishment/snapshots.
    """
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name="items",
        db_index=True,
    )
    product = models.ForeignKey(
        "commerce.Product",
        on_delete=models.CASCADE,
        related_name="requisition_items",
    )
    product_sku = models.CharField(max_length=100, blank=True, default="")
    description = models.CharField(max_length=255, blank=True, default="")

    requested_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal("1.000"),
    )
    unit_of_measure = models.CharField(max_length=30, blank=True, default="Units")
    warehouse = models.ForeignKey(
        "commerce.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    required_by_date = models.DateField(null=True, blank=True)

    estimated_unit_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    estimated_total_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    replenishment_proposal = models.ForeignKey(
        ReplenishmentProposal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    comparison_snapshot = models.ForeignKey(
        SupplierComparisonSnapshot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "procurement_purchase_requisition_items"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.requisition.requisition_number} Line: {self.product.name} x {self.requested_quantity}"

    def save(self, *args, **kwargs):
        self.estimated_total_cost = (Decimal(str(self.requested_quantity)) * Decimal(str(self.estimated_unit_cost))).quantize(Decimal("0.01"))
        super().save(*args, **kwargs)


class RequisitionApprovalStep(models.Model):
    """
    Sequential multi-level approval record for a Purchase Requisition.
    Tracks designated approver, actual decision-maker, comments, and timestamps.
    """
    class StepDecision(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        RETURNED = "returned", "Returned for Revision"

    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name="approval_steps",
        db_index=True,
    )
    level = models.PositiveIntegerField(default=1)
    level_name = models.CharField(max_length=100, default="Department Approval")

    assigned_approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_pr_steps",
    )
    actual_approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="decided_pr_steps",
    )

    decision = models.CharField(
        max_length=20,
        choices=StepDecision.choices,
        default=StepDecision.PENDING,
    )
    decision_timestamp = models.DateTimeField(null=True, blank=True)
    comments = models.TextField(blank=True, default="")

    class Meta:
        db_table = "procurement_requisition_approval_steps"
        ordering = ["requisition", "level"]
        unique_together = [("requisition", "level")]

    def __str__(self) -> str:
        return f"{self.requisition.requisition_number} - Level {self.level} ({self.level_name}): {self.decision}"


# =============================================================================
# STEP 9: PURCHASE ORDER & SUPPLIER PORTAL MODELS
# =============================================================================

class PurchaseRequisitionOrderLink(models.Model):
    """
    Audit bridge between an approved Requisition item and a Purchase Order item.
    Tracks allocated/fulfilled quantity, preventing over-commitment while supporting partial orders.
    """
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name="order_links",
        db_index=True,
    )
    requisition_item = models.ForeignKey(
        PurchaseRequisitionItem,
        on_delete=models.CASCADE,
        related_name="order_links",
        db_index=True,
    )
    order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.CASCADE,
        related_name="requisition_links",
        db_index=True,
    )
    order_item = models.ForeignKey(
        "commerce.OrderItem",
        on_delete=models.CASCADE,
        related_name="requisition_links",
        db_index=True,
    )
    allocated_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal("0.000"),
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "procurement_requisition_order_links"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"PR Item {self.requisition_item_id} -> PO Item {self.order_item_id} ({self.allocated_quantity})"


class PurchaseOrderAcknowledgment(models.Model):
    """
    Formal supplier acknowledgment record for an issued Purchase Order.
    Captures supplier response: accepted, clarification_requested, declined.
    """
    class AcknowledgmentStatus(models.TextChoices):
        PENDING = "pending", "Pending Acknowledgment"
        ACCEPTED = "accepted", "Accepted by Supplier"
        CLARIFICATION = "clarification_requested", "Clarification Requested"
        DECLINED = "declined", "Declined by Supplier"

    order = models.OneToOneField(
        "commerce.Order",
        on_delete=models.CASCADE,
        related_name="acknowledgment",
        db_index=True,
    )
    status = models.CharField(
        max_length=32,
        choices=AcknowledgmentStatus.choices,
        default=AcknowledgmentStatus.PENDING,
        db_index=True,
    )
    acknowledged_by = models.ForeignKey(
        "portal.PortalUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="po_acknowledgments",
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    supplier_notes = models.TextField(blank=True, default="")
    promised_delivery_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_purchase_order_acknowledgments"
        ordering = ["-id"]

    def __str__(self) -> str:
        return f"PO #{self.order_id} Ack: {self.status}"


class SupplierDeliveryScheduleProposal(models.Model):
    """
    Structured delivery schedule milestones proposed by the external supplier.
    """
    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.CASCADE,
        related_name="delivery_schedules",
        db_index=True,
    )
    proposed_date = models.DateField(db_index=True)
    proposed_quantity = models.DecimalField(max_digits=14, decimal_places=3)
    milestone_label = models.CharField(max_length=150, blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PROPOSED,
        db_index=True,
    )
    response_notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "procurement_supplier_delivery_schedules"
        ordering = ["proposed_date", "id"]

    def __str__(self) -> str:
        return f"PO #{self.order_id} Schedule: {self.proposed_quantity} on {self.proposed_date} ({self.status})"


class SupplierClarificationMessage(models.Model):
    """
    Structured communication thread between Buyer (ERP) and Supplier (Portal) on a PO.
    """
    class SenderRole(models.TextChoices):
        BUYER = "buyer", "Buyer (ERP)"
        SUPPLIER = "supplier", "Supplier (Portal)"

    order = models.ForeignKey(
        "commerce.Order",
        on_delete=models.CASCADE,
        related_name="clarification_messages",
        db_index=True,
    )
    sender_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_po_clarifications",
        help_text="Internal ERP User if sent by buyer",
    )
    sender_portal_user = models.ForeignKey(
        "portal.PortalUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_po_clarifications",
        help_text="Portal User if sent by supplier",
    )
    sender_role = models.CharField(
        max_length=20,
        choices=SenderRole.choices,
        default=SenderRole.SUPPLIER,
        db_index=True,
    )
    subject = models.CharField(max_length=255, blank=True, default="")
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "procurement_supplier_clarification_messages"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"PO #{self.order_id} Msg by {self.sender_role}: {self.subject or self.message[:30]}"





