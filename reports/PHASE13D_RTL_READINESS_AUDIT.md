# PHASE 13D — RTL READINESS AUDIT
## INCREMENT 13D-1: RIGHT-TO-LEFT LAYOUT & BIDIRECTIONAL READINESS

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Scope:** Architectural Audit of CSS Frameworks, Layout Direction, DataTables, and Flex/Grid BiDi Compatibility

---

## 1. EXECUTIVE OVERVIEW

Right-to-Left (RTL) localization is mandatory for supporting Middle Eastern and North African expansion languages, primarily **Arabic (`ar`)**, **Urdu (`ur`)**, **Persian / Farsi (`fa`)**, and **Hebrew (`he`)**.

This audit evaluates the current Billentra CRM frontend design system, Bootstrap integration, and custom CSS to identify RTL readiness and transition requirements.

---

## 2. CSS FRAMEWORK & DOM INFRASTRUCTURE

| Component / Layer | Current Implementation | RTL Transition Requirement | Readiness Level |
| :--- | :--- | :--- | :---: |
| **CSS Framework** | Bootstrap 5.3.x | Bootstrap 5 provides native RTL support via `<html dir="rtl" lang="ar">` and `bootstrap.rtl.min.css`. | **High (Native Support)** |
| **Grid & Flexbox Classes** | Extensive use of physical utilities (`ms-auto`, `me-2`, `ps-3`, `pe-4`) | Bootstrap 5 logical properties (`start`/`end`) automatically flip direction in RTL mode without CSS overrides. | **High (Logical Standards)** |
| **Physical Direction Overrides** | Legacy custom styles using hardcoded `float: left;`, `margin-left: 20px;`, `text-align: right;` | Must be audited and refactored into logical CSS (`margin-inline-start`, `text-align: start`) or utility classes. | **Medium (Refactor Needed)** |
| **Sidebar & Offcanvas Layout** | Left-anchored fixed sidebar (`width: 250px`, `left: 0`) | Must dynamically anchor to right side (`right: 0`, `border-left` instead of `border-right`) when `dir="rtl"`. | **Medium (Theme Override)** |
| **Navigation Icons & Carets** | Chevron icons (`bi-chevron-right`) for submenus | Chevrons, back arrows, and pagination controls must mirror horizontally via CSS `transform: scaleX(-1)`. | **Medium (Icon Rules)** |
| **DataTables & Grids** | DataTables and custom table renderers | DataTables supports RTL via language JSON configurations and flipped header sorting indicators. | **High (Standard Library)** |

---

## 3. BIDIRECTIONAL (BiDi) DATA ISOLATION

In an enterprise accounting ERP, text and numeric data regularly mix languages (e.g., an Arabic party ledger entry displaying an English Invoice No. `INV-2026-001` or Indian phone number `+919876543210`):

1. **Numeric & Currency Strings:**
   - Financial numbers, bank account numbers, UPI IDs, and currency amounts must maintain Left-to-Right orientation even within an RTL page flow.
   - **Enforcement Mechanism:** Wrap financial fields and numeric spans with `dir="ltr"` or CSS `unicode-bidi: embed; direction: ltr;`.
2. **Document & Invoice Numbering:**
   - Invoice IDs (`INV-149`), tax identification numbers (GSTIN/VAT), and SKU codes must never be reversed by bidirectional text algorithms.
   - **Enforcement Mechanism:** Standardize code snippets and reference identifiers with `<span dir="ltr">`.

---

## 4. TEMPLATE INTEGRATION BLUEPRINT

When an RTL language is activated by the resolution engine:
```html
<!-- Base Template Shell Dynamic BiDi Configuration -->
<html lang="{{ LANGUAGE_CODE }}" dir="{% if LANGUAGE_BIDI %}rtl{% else %}ltr{% endif %}">
<head>
    {% if LANGUAGE_BIDI %}
        <link rel="stylesheet" href="{% static 'vendor/bootstrap/css/bootstrap.rtl.min.css' %}">
        <link rel="stylesheet" href="{% static 'css/app.rtl.css' %}">
    {% else %}
        <link rel="stylesheet" href="{% static 'vendor/bootstrap/css/bootstrap.min.css' %}">
        <link rel="stylesheet" href="{% static 'css/app.css' %}">
    {% endif %}
</head>
```
*Note: `LANGUAGE_BIDI` is a standard Django template context variable populated automatically by `django.template.context_processors.i18n`.*

