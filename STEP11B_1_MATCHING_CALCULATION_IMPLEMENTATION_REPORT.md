# STEP 11B-1 — MATCHING CALCULATION IMPLEMENTATION REPORT

**Project:** JaisTech ERP / Billentra  
**Phase:** Phase 11B-1 — Matching Calculation Correctness ONLY  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Status:** IMPLEMENTED & VERIFIED  

---

## 1. Scope & Strict Boundaries Enforced

Phase 11B-1 was implemented strictly within authorization boundaries:
- **Included:** Three-way matching calculation correctness, line-identity matching, cumulative accepted/billed/debit-note accounting, `ProductUnit` normalization, tax/GST/discount/freight/round-off calculations, configurable `core_settings` tolerance policy, duplicate normalized invoice detection, beginner-friendly Hinglish UI comparison, and verification tests.
- **Excluded (Untouched):**
  - `11B-2` GL & stock posting ownership/idempotency (`accept_grn`, `approve_and_post_financials`, `ledger/signals.py`, `ledger/services/posting.py` untouched).
  - `11B-3` Payment holds & `ReturnNote` posting redesign untouched.
  - `11B-4` SoD / RBAC / APGS redesign untouched (`resolve_exception` untouched).
  - `11B-5` New schema migrations (`makemigrations --check --dry-run` verified **0 pending migrations**).
  - Historical vouchers `TXN 805–811` untouched.

---

## 2. Modified & Added Backend Components

### 2.1 Configurable Tolerance Policy (`core_settings/services.py`)
- Registered `procurement_match_tolerance_policy` (`data_type="json"`, `scope="user"`) under the `financial` settings category in `SETTINGS_REGISTRY`.
- Default policy values:
  - `qty_over_bill_tolerance_pct`: `"0.00"` (strict zero over-billing default)
  - `rate_variance_tolerance_pct`: `"2.00"`
  - `rate_variance_max_abs`: `null` (optional absolute ₹ per-unit cap)
  - `gst_rate_tolerance_pct`: `"0.00"` (strict GST slab match by default)
  - `tax_amount_rounding_tolerance`: `"0.50"`
  - `freight_tolerance_amount`: `"0.00"`
  - `header_round_off_max`: `"1.00"`
  - `allow_partial_invoicing`: `true`
- Tenant-isolated via `SettingValue(definition, owner=owner)` with read-only fallback when absent (`ThreeWayMatchingService.get_match_tolerance_policy(owner)`).

### 2.2 Rebuilt Three-Way Matching Calculation Engine (`procurement/grn_workflow_service.py`)
Implemented in `ThreeWayMatchingService`:
1. **Cumulative Billable Quantity Accounting:**
   - Supports primary GRN plus optional `additional_grn_ids` belonging to the same `owner` and `purchase_order`.
   - Sums `accepted_quantity` across all linked GRNs; excludes `rejected_quantity`, `damaged_quantity`, `hold_quantity`, and unreceived `short_quantity`.
   - Deducts prior active `PurchaseInvoice` billed quantities (`PurchaseItem`, converted to base unit), excluding `cancelled`, `void`, `rejected`, `failed`, and `duplicate` statuses.
   - Deducts `POSTED` purchase `ReturnNote` (`note_type="debit"`, `status="posted"`) item quantities; ignores `draft` and `cancelled` return notes.
2. **Line-Identity Matching Hierarchy (No `.first()` Product Guessing):**
   - Resolves invoice lines via explicit hierarchy: `grn_item_id` → `po_item_id` → unique unallocated `product_id`.
   - Detects and flags duplicate `grn_item_id` / `po_item_id` references, conflicting GRN-to-PO mappings, multiple PO lines sharing a product without explicit mapping (*Ambiguous SKU match*), missing GRN lines for ordered items, and extra/unlinked lines (`product=None`) without raising `AttributeError`.
3. **Unit Normalization via `ProductUnit`:**
   - Converts invoice quantities and unit rates to product base units using tenant-scoped `ProductUnit` multipliers and synonyms.
   - Flags unconfigured unit conversions cleanly (*Unit conversion missing*).
4. **Rate, Tax/GST, Discount, Freight & Round-Off Variance Engine:**
   - Compares normalized base rates net of item-level discounts and accounts cleanly for PO header discounts whether mirrored at invoice header level or item level (`test_19_item_and_header_discount_reconciliation`).
   - Enforces strict GST slab comparison (`gst_rate_tolerance_pct = 0.00`) separately from GST rounding tolerance (`tax_amount_rounding_tolerance = ₹0.50`), ensuring GST slab mismatches (e.g., `0% vs 18%` on `INV-SUPP-TAX-ERR` or `12% vs 18%`) are flagged as `TAX_MISMATCH`.
   - Supports GST-inclusive (`is_gst_inclusive`) taxable base & tax extraction.
   - Reconciles `freight_charges` + `other_charges` against `po.bill_sundry_total()`, header discount shortfalls, and header round-off arithmetic (`header_round_off_max`).
5. **Normalized Duplicate Invoice Number Check & Audit Snapshot:**
   - `normalize_invoice_number()` strips whitespace and punctuation (e.g., `SUP/2026-009` vs ` sup 2026 009 `) across active sibling invoices for the supplier and classifies duplicates as `DUPLICATE_INVOICE`.
   - Persists full line comparison audit, linked GRNs, and tolerance snapshot in `PurchaseInvoice.metadata["step11b1_audit"]` with zero new migrations.
6. **Beginner-Friendly Comparison Helper:**
   - `build_match_comparison_context(match)` builds plain-language Hinglish discrepancy explanations (*Maal ki Ginti mein Fark*, *Rate mein Antar*, *Tax / GST mein Antar*, *Bhada / Extra Charge mein Antar*) and per-line 3-way breakdowns for the UI.

### 2.3 Controller & Views (`procurement/views_grn_workflow.py`)
- Updated `three_way_match_dashboard`, `perform_three_way_match`, `match_detail`, and `exception_queue`:
  - Supports multi-GRN `additional_grn_ids` / `additional_grn_ids_csv` submission.
  - Includes `OVER_INVOICED`, `OVER_RECEIVED`, and `DUPLICATE_INVOICE` in `exceptions_count` and `exception_queue`.
  - Passes `comparison` from `build_match_comparison_context(match)` and `tolerance_policy` to templates.
  - Prevents raw exception traceback leakage to users on invalid/non-numeric POST inputs.
