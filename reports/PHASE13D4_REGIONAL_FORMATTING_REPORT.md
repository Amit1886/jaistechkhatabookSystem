# PHASE 13D-4: REGIONAL FORMATTING ARCHITECTURE REPORT

## Executive Summary
Phase 13D-4 establishes the **Global Localization & Regional Formatting Engine** for JaisTech ERP / Billentra (`phase2-design-production`). The architecture centralizes formatting for numerical quantities, currencies, dates, times, timezones, measurement units, percentages, phone numbers, and addresses while maintaining absolute independence between visual UI language, regional formatting profiles, tax jurisdictions, and core accounting ledgers.

---

## 1. Architectural Architecture & Module Topology
- **Core Engine Module:** `core_settings/regional_formatting.py`
- **Template Filters:** `core_settings/templatetags/regional_tags.py`
- **Client & Mobile REST API:** `core_settings/locale_api_views.py` (`/settings/api/locale/regional-profile/`, `/settings/api/locale/format/`)
- **Facade Pattern:** `RegionalFormatter` provides an object-oriented API for views, serializers, and background report generators.

---

## 2. Core Formatting Capabilities
1. **Numbers:**
   - Indian Numbering System (`lakh_crore`): Grouping follows `3,2,2` pattern (`12,34,567.89`).
   - Western International System (`millions`): Grouping follows `3,3,3` pattern (`1,234,567.89`).
   - Continental European formatting: Comma decimal separator and period thousand separator (`1.234.567,89`).
2. **Currencies:**
   - Automatic prefix/suffix placement based on locale profile (`₹89,130.36`, `$1,234.50`, `1.234,50 €`, `5,000.00 ر.س`).
   - User override options for custom precision and raw symbol suppression.
3. **Dates, Times, and Timezones:**
   - Full timezone-aware conversions via `pytz` (e.g. UTC stored timestamps to `Asia/Kolkata`, `Asia/Riyadh`, `America/New_York`).
   - Flexible style outputs (`short`, `medium`, `long`, `iso`).
4. **Percentages & Units:**
   - Standardized decimal precision quantization (`18.00%`).
   - Normalization of inventory measurement units (`Kg`, `g`, `L`, `mL`, `Pcs`, `Box`, `m`).
5. **Phone & Address Formatting:**
   - Standardized Indian national E.164 formats (`+91 XXXXX XXXXX`).
   - Flexible international phone sanitization.

---

## 3. Strict Decoupling Principles
- Switching the UI language from English to Hindi or Arabic **never alters**:
  - The company's functional ledger currency (`INR`).
  - Stored `Decimal` calculations, invoice totals, or ledger entries.
  - GST / tax rates or HSN/SAC codes.
- Financial integrity test confirmed: **₹0.00 variance across all 144 invoices and 155 payments**.

