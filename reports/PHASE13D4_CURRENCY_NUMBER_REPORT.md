# PHASE 13D-4: CURRENCY & NUMBERING ARCHITECTURE REPORT

## Overview
Financial systems require precision-safe number rendering without loss of significant digits or floating-point artifacts. In Billentra ERP, the numbering and currency subsystem separates internal mathematical representations (`Decimal`) from locale display rules.

---

## 1. Number Grouping Comparison
### A. Indian Numbering System (`lakh_crore`)
- **Pattern:** Last 3 digits grouped together, followed by groups of 2 digits infinitely to the left.
- **Example:**
  - `1000` -> `1,000.00`
  - `100000` -> `1,00,000.00` (1 Lakh)
  - `1000000` -> `10,00,000.00` (10 Lakhs)
  - `10000000` -> `1,00,00,000.00` (1 Crore)
  - `12345678.90` -> `1,23,45,678.90`

### B. International Numbering System (`millions`)
- **Pattern:** Groups of 3 digits separated evenly (`3,3,3`).
- **Example:**
  - `1000000` -> `1,000,000.00` (1 Million)
  - `10000000` -> `10,00,0000.00` (10 Million)
  - `12345678.90` -> `12,345,678.90`

### C. European Formatting (`de_DE`)
- **Pattern:** Period as thousands separator, comma as decimal delimiter.
- **Example:**
  - `1234567.89` -> `1.234.567,89`

---

## 2. Currency Formatting Matrix
| Currency | Code | Symbol | Position | Sample Formatted Amount |
| :--- | :--- | :--- | :--- | :--- |
| Indian Rupee | `INR` | ₹ | Before | `₹89,130.36` |
| US Dollar | `USD` | $ | Before | `$1,234.50` |
| Euro | `EUR` | € | After | `1.234,50 €` |
| British Pound | `GBP` | £ | Before | `£1,234.50` |
| Saudi Riyal | `SAR` | ر.س | After | `5,000.00 ر.س` |
| UAE Dirham | `AED` | د.إ | After | `5,000.00 د.إ` |

---

## 3. Mathematical Safety & Invariance
1. **No In-Place Modification:** The formatting engine only receives numbers and returns formatted unicode strings; it never mutates model fields.
2. **Rounding Strategy:** Strict `ROUND_HALF_UP` quantization preserves statutory accounting rules.
3. **Negative Numbers:** Appropriately formatted with leading minus signs or accounting parentheses without corrupting currency placement (`-₹54,321.12`).

