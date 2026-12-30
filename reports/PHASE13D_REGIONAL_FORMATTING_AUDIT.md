# PHASE 13D — REGIONAL FORMATTING AUDIT
## INCREMENT 13D-1: DATES, NUMBERS, CURRENCY & JURISDICTION SEPARATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Scope:** Architectural Audit of Locale-Specific Formatting, Number Grouping, and Currency Independence

---

## 1. CORE PRINCIPLE: LANGUAGE VS. JURISDICTION INDEPENDENCE

A critical architectural distinction verified during this audit:
> **Language selection must NEVER trigger automatic currency exchange, alter decimal precision, or switch tax jurisdiction.**

- A user selecting **Hindi (`hi`)** or **Arabic (`ar`)** is choosing an interface display language.
- The company's functional ledger currency remains **Indian Rupee (`INR`)** (or configured tenant currency), and tax calculations remain strictly governed by the company's fiscal rules (e.g. GST in India, VAT in GCC).
- Stored financial fields in SQLite/PostgreSQL remain strictly typed `Decimal(max_digits=14, decimal_places=2)` with **zero modification to historical accounting data**.

---

## 2. NUMBER GROUPING & DECIMAL FORMATTING AUDIT

| Region / Locale Code | Number Grouping Style | Example Formatting (Ten Lakh / One Million) | Implementation Mechanism | Current Status |
| :--- | :--- | :--- | :--- | :---: |
| **Indian (`en_IN`, `hi_IN`, etc.)** | Lakh / Crore (`##,##,###.##`) | `10,00,000.00` | Custom `indian_number_format` filter | **Implemented in Ledger** |
| **International Western (`en_US`, `de_DE`)** | Thousands / Millions (`###,###,###.##`) | `1,000,000.00` | Standard Django `django.contrib.humanize` | **Standard Built-in** |
| **Continental European (`fr_FR`, `es_ES`)** | Space / Period separators (`### ###,##`) | `1 000 000,00` | Django `L10N` format localization | **Needs Catalog Setup** |

### Formatting Rules & Safety Constraints:
- Stored database values: Always unformatted numbers (`1000000.00`).
- Presentation layer only: Formatted using template filters or frontend formatters.
- Input parsing: Backend form validators must strip commas/spaces prior to `Decimal` conversion to prevent `InvalidOperation` exceptions.

---

## 3. DATE, TIME & TIMEZONE ARCHITECTURE

### Current State:
- `USE_TZ = True` in [`khatapro/settings.py`](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/khatapro/settings.py).
- Default platform timezone: `TIME_ZONE = "Asia/Kolkata"`.
- Date formatting: Predominantly ISO `YYYY-MM-DD` or Indian `DD/MM/YYYY`.

### Multi-Locale Requirements:
1. **Locale-Aware Date Filters:** Standardize templates on `{{ date_value|date:"SHORT_DATE_FORMAT" }}` and `{{ time_value|time:"TIME_FORMAT" }}` rather than hardcoded format strings (`d/m/Y`).
2. **First Day of the Week:** Configurable per tenant (e.g., Monday in Europe, Sunday in US/India, Saturday in Middle East) for calendar views and weekly scheduled delivery calculations.
3. **Timezone Normalization:** Display times in tenant/branch timezone while storing UTC in the database.

---

## 4. CURRENCY SYMBOL & PRECISION ARCHITECTURE

1. **Symbol Presentation:**
   - Indian Rupee: `₹` or `Rs.`
   - US Dollar: `$`
   - Euro: `€`
   - UAE Dirham: `AED` or `د.إ`
2. **Precision Guardrails:**
   - Precision is determined exclusively by the tenant's base currency configuration (typically 2 decimal places, or 3 for currencies like KWD/BHD), never by UI language selection.
3. **No Automatic Conversion:** No multi-currency ledger conversions occur when changing user languages. Any future multi-currency support will operate through explicit Forex transaction vouchers.

