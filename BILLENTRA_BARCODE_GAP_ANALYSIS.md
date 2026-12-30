# BILLENTRA — BARCODE SYSTEM GAP ANALYSIS

**Project:** JaisTech ERP / Billentra  
**Date:** 2026-11-28 (Strictly Read-Only Design Analysis)  
**Baseline Reference:** [BILLENTRA_BARCODE_EXISTING_FEATURE_INVENTORY.md](BILLENTRA_BARCODE_EXISTING_FEATURE_INVENTORY.md)

---

## 1. Critical Architectural & Security Gaps

| Gap ID | Severity | Component / File | Observed Defect | Business / Integrity Risk |
|---|---|---|---|---|
| **BG-01** | **CRITICAL** | `commerce/models.py:44–68` vs `products/models.py:18–93` | ERP (`commerce`, `procurement`, `ledger`) runs on `commerce.Product` (no `barcode` column; `sku` globally unique instead of per-owner), while POS (`pos/views.py:218, 363`) uses unscoped `products.Product`. | Barcode scanned via `barcode_lookup_api` returns `commerce.Product.id`, causing `400 Product not found` or **wrong item billed** inside `POST /api/v1/pos/checkout/`! Global `sku` causes cross-tenant collisions. |
| **BG-02** | **CRITICAL** | `scanner_config/views.py:8–22`, `pos/views.py:55–96, 225, 865, 935` | `ScannerConfigViewSet`, `ScanEventViewSet`, `POSTerminalViewSet`, `POSSessionViewSet`, `POSHoldBillViewSet`, `POSReprintLogViewSet`, `catalog()`, and POS APIs lack `owner`/`user` filtering; `product_edit`/`product_delete` (`commerce/views.py:1230, 1299`) lack `@login_required`. | Cross-tenant IDOR exposure of scanner configs, scan logs, terminals, cash movements, and global product leaks. |
| **BG-03** | **HIGH** | `commerce/views.py:4702–4706` (`barcode_lookup_api`) | `SupplierProductAlias.objects.filter(alias_code__iexact=barcode)` queries a non-existent column (silently catching `FieldError`), lacks `owner` filtering, and does not check unit/variant/batch barcodes. | Supplier/pack-level barcode aliases silently fail to resolve. |
| **BG-04** | **HIGH** | `commerce/templates/commerce/add_order.html:255`, `add_order_smooth.html:163`, `add_order_enhanced.js:16–20, 365` | Templates bind `data-barcode="{{ prod.barcode|default:'' }}"` (always blank), while `add_order_enhanced.js` aborts in `busy-order-pc` mode leaving camera scan (`#startScan`) dead and buggy (`new Html5Qrcode("scanner").stop()`). | Barcode scanning in `Add Order` silently fails for manufacturer barcodes and camera scanning never starts. |
| **BG-05** | **HIGH** | `commerce/views.py:4740–4794` (`scanner_billing_settings_api`) | References 10 setting keys (`scanner_billing_enabled`, etc.) absent from `core_settings/services.py` `SETTINGS_REGISTRY` (`barcode_rules`, `label_printing`, `camera_scan`, etc.). | Scanner settings UI silently drops/resets user configuration. |
| **BG-06** | **MEDIUM** | `pos_terminal.js:947–991` vs `kiosk.html:1525` | `pos_terminal.js` depends only on experimental Chromium `window.BarcodeDetector` despite `static/libs/html5-qrcode.min.js` already existing locally in the repo. | POS camera scanning fails on Firefox, Safari, and desktop webviews lacking `BarcodeDetector`. |
| **BG-07** | **MEDIUM** | `printer_config/`, `procurement/templates/procurement/batch_detail.html`, `commerce/templates/commerce/product_*.html` | `python-barcode` + `qrcode` + `@page` `custom`/`pos_58`/`pos_80` already work in `printer_config/services/template_renderer.py`, **but** no Label Document Type, Label PDF sheet/roll generator, or UI Print Label action exists anywhere. Also `pos_terminal.js:820` & `kiosk.html:1161` rely on external `api.qrserver.com` (offline failure). | Shopkeepers cannot generate, preview, or print product/MRP/SKU/batch barcode labels locally or reliably on thermal/A4 printers. |
| **BG-08** | **MEDIUM** | `printer_config/services/printer_engine.py:92`, `pos_engine.py:314–342`, `pos_terminal.js:807–863` | Direct USB/Bluetooth/ESC-POS printing does not exist (`hardware_direct_escpos_available: False`), and `printReceipt()` ignores `config.printerType` (`thermal58`/`thermal80`/`a4`). | UI dropdown implies direct thermal format switching without honoring `58mm`/`80mm` width or real printer bridge notices. |
| **BG-09** | **MEDIUM** | `OrderItem` / `PurchaseItem` / `SalesVoucherItem` / `Product` | No historical barcode snapshot field on line items or audit trail when product/barcode edits happen; no `inactive`/`deleted` product status field (`Product` only hard-deletes or has zero archive flag). | Re-assigning a barcode later could mislead historical invoice lookup unless transaction lines snapshot identifiers and deletions are guarded. |
| **BG-10** | **LOW** | `scanner_config/`, `printer_config/`, `commerce/views.py:4681` | **Zero** unit or browser tests cover `barcode_lookup_api`, `printer_config`, `scanner_config`, `selfcheckout scan`, or `pos` barcode scanning. | Regressions go undetected. |

---

## 2. Explicit Scope Boundary Between Immediate Code Fixes vs Deferred Schema Changes

To protect repository stability and honor phase boundaries:
- **Code-Safe Immediate Fixes (Zero Migrations Needed):** Fix IDOR/tenant scoping in `scanner_config`/`pos`/`commerce`, repair `SupplierProductAlias` lookup & `scanner_billing_settings_api` keys, wire `html5-qrcode.min.js` + offline `qrcode`/`python-barcode` data URIs, bridge `commerce.Product` to POS cleanly, fix `add_order_enhanced.js` & USB/HID scan listeners, and expose SKU-based/Code128 label printing via `printer_config`.
- **Schema Additions (`11B-5` or Approved Barcode Migration Step):** Add tenant-scoped `barcode`, `barcode_type`, `mrp`, `is_active` (plus optional `ProductBarcode` multi-barcode/unit/variant mapping table, `SupplierProductAlias.alias_barcode`, `BarcodeAuditLog`, and transaction line `scanned_barcode` snapshots) with safe `UniqueConstraint`s.
