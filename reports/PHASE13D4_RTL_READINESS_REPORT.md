# PHASE 13D-4: RTL READINESS & BIDI PROTECTION AUDIT

## Overview
Phase 13D-4 prepares Billentra ERP for seamless Right-to-Left (RTL) languages such as Arabic (`ar`), while enforcing strict safety protocols to ensure financial identifiers, mathematical figures, invoice serial numbers, phone numbers, and GSTIN codes remain strictly Left-to-Right (LTR).

---

## 1. Directional Layout Architecture
- **HTML Container:** Handled dynamically via `html[dir="rtl"]`.
- **CSS Foundation:** Defined in `static/css/rtl_foundation.css`.
- **Symmetric Flip:**
  - Sidebar toggles from left to right.
  - Form labels align right.
  - Chevron navigation icons mirror (`bi-chevron-right` mirrors horizontally).

---

## 2. Mandatory BiDi Protection (Bidirectional Text Isolation)
In RTL mode, standard browser layout engines attempt to reverse strings containing mixed characters and digits. To prevent severe accounting errors (e.g. displaying ₹15,000 as 000,15₹ or reversing bank accounts), the system mandates BiDi isolation.

### Protected Classes:
- `.currency-amount`: Enforces `direction: ltr !important; unicode-bidi: isolate !important;`
- `.invoice-number`: Enforces `direction: ltr !important; unicode-bidi: isolate !important;`
- `.gstin-code`: Enforces `direction: ltr !important; unicode-bidi: isolate !important;`
- `.account-number`: Enforces `direction: ltr !important; unicode-bidi: isolate !important;`
- `.phone-number`: Enforces `direction: ltr !important; unicode-bidi: isolate !important;`
- `.transaction-id`: Enforces `direction: ltr !important; unicode-bidi: isolate !important;`

---

## 3. Production Activation Guardrail
- Arabic language code (`ar`) remains registered as `enabled: False` in `core_settings/language_registry.py` until the human verification audit in Phase 13D-5 is performed.
- RTL layout stylesheets and BiDi isolation classes are fully compiled and verified ready.

