# BILLENTRA BATCH 2 — PRODUCT PRICING REPORT

- **Models (`commerce/models.py`):** Extended `Product` with `purchase_price`, `wholesale_price`, `distributor_price`, `min_selling_price`, `target_margin_percent`, `gst_inclusive_purchase`, `gst_inclusive_sale`, `purchase_discount_percent`, `sale_discount_percent`, `freight_per_unit`, `other_charges_per_unit`, `base_unit_conversion`. Added `ProductPriceHistory` and `CustomerProductPrice`.
- **Service (`commerce/services/pricing_service.py`):**
  - `calculate_pricing_metrics`: Pure `Decimal` calculation for Basic (Gross Profit, Gross Margin %, Markup %), Advanced (GST inclusive/exclusive stripping, discounts, freight, landed cost), and zero-cost/zero-sale division guards.
  - `validate_selling_price`: Enforces `min_selling_price` with authorized staff/superuser override.
  - `record_price_change`: Audit trail in `ProductPriceHistory`.
- **Form (`commerce/forms.py`):** Updated `ProductForm` with all pricing fields.