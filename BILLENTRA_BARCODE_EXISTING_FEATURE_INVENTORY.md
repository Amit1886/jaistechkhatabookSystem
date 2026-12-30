# BILLENTRA — EXISTING BARCODE, SCANNER & LABEL PRINT FEATURE INVENTORY

**Project:** JaisTech ERP / Billentra  
**Audit Date:** 2026-11-28 (Strictly Read-Only Codebase Inspection)  
**Scope:** Models, Migrations, Libraries, Services, APIs, Views, Templates, JavaScript, Settings, Permissions & Tests

---

## 1. Already Implemented Features

### 1.1 Data Models & Identifiers
| App / File | Model (Lines) | Relevant Fields & DB Constraints | Tenant Scoped? |
|---|---|---|---|
| `commerce/models.py` | `Product` (`L44–68`) | `sku` (`CharField(50, unique=True)` — globally unique!), `unit`, `hsn_code`, `gst_rate`, `stock`, `min_stock`, `price`, `owner` FK (nullable). **Has NO `barcode` field.** | Partial (`owner` nullable; `sku` global) |
| `commerce/models.py` | `Stock` (`L87–97`) | `product`, `warehouse`, `quantity` (`IntegerField`), `unique_together=("product","warehouse")` | Via `product.owner` |
| `commerce/models.py` | `Order` / `OrderItem` / `Invoice` | `invoice_number`, `OrderItem.raw_name`, `Invoice.number` (via `CentralIdentityService`), `Invoice.payment_link` (`upi://pay?...`) | Yes (`owner`) |
| `products/models.py` | `Product` (`L18–93`) | `sku` (`unique=True`), `barcode` (`CharField(128, unique=True, db_index=True)`), `hs_code`, `Index(fields=["sku","barcode"])` | **No** (no `owner` FK) |
| `apps/platform/core/models.py` | `Product`, `ProductAttribute`, `ProductVariant` (`L297–345`) | Tenant-scoped `sku`, `barcode`, `attributes` JSON (`unique_together=("tenant","sku")`) | Yes (`tenant`) — **unused by `commerce`/`pos`** |
| `procurement/models.py` | `ProductUnit` (`L414–454`) | `owner`, `product` (`commerce.Product`), `unit_name`, `multiplier`, `synonyms` JSON, `UniqueConstraint(["owner","product","unit_name"])` | Yes (`owner`) |
| `procurement/models.py` | `ProductBatch` (`L1255–1348`) | `owner`, `batch_code` (`unique=True`), `batch_number`, `product`, `warehouse`, `grn`, `manufacturing_date`, `expiry_date` | Yes (`owner`) |
| `procurement/models.py` | `SupplierProduct` (`L12–143`) | `supplier_sku`, `UniqueConstraint(["owner","product"], condition=is_preferred=True)` | Yes (`owner`) |
| `procurement/models.py` | `SupplierProductAlias` (`L457–505`) | `owner`, `supplier`, `raw_name`, `normalized_name`, `product` (**no `alias_code` / `barcode` field**) | Yes (`owner`) |
| `pos/models.py` | `POSTerminal` (`L6–84`) | `terminal_id`, `user`, `warehouse`, `mode` (`pc`/`tablet`/`mobile`), `shortcuts`, `scanner_feedback_sound`, `scanner_feedback_vibration`, `offline_mode_enabled` | Owner field `user` (not filtered in ViewSet) |
| `selfcheckout/models.py` | `CheckoutCartItem` (`L53–72`) | `barcode` (`CharField(80)`), `KioskDevice` (`scanner_status`, `printer_status`, `camera_status`) | Yes (`session`) |
| `scanner_config/models.py` | `ScannerConfig` (`L5–25`), `ScanEvent` (`L27–36`) | `scanner_type` (`laser`/`ccd`/`qr_2d`/`bluetooth`/`usb_hid`/`camera`), `barcode_types_supported`, `scanning_delay_ms`, `auto_submit`, `sound_enabled`, `camera_constraints`, `ScanEvent.raw_code` | Model has `user` FK (API ViewSet lacks filtering) |
| `printer_config/models.py` | `PrinterConfig` (`L5–29`), `PrintPaperSize`, `PrintDocumentType`, `PrintTemplate`, `UserPrintTemplate`, `PrintRenderLog` | `printer_type` (`thermal_58`/`thermal_80`/`a4`), `connection_type` (`usb`/`bluetooth`/`cups`/`network`), `include_qr`, `include_barcode`, `PrintPaperSize` (`custom` dimensions) | Partial (`user` FK on config/log) |
| `retail_os/models.py` | `IoTDevice` (`L364–400`), `PackingTask` (`L499`) | `THERMAL_PRINTER`, `BARCODE_SCANNER`, `barcode_verified` | Tenant-aware (`retail_os`) |
| `jaistech_erp/models.py` | `Product` (`L159–182`) | Legacy separate `sku` + `barcode` (`unique_together=("business","sku")`) | `business` |

### 1.2 Installed Python Libraries (`.venv`) & Static Vendor Assets
- **Python (`.venv` & `requirements.txt`):**
  - `python-barcode==0.15.1` (`requirements.txt:51`) — Code128/EAN PNG/SVG generation with `ImageWriter`.
  - `qrcode==8.2` (`requirements.txt:50`) — QR PIL PNG generation.
  - `pillow==11.3.0`, `reportlab==3.6.13`, `xhtml2pdf==0.2.11` (`accounts/utils.py:44 render_to_pdf_bytes`), `PyMuPDF==1.24.10`, `pypdf==6.18.0`, `svglib==1.5.1`.
  - **Absent:** `python-escpos`, `pyzbar`, `zxing`, `weasyprint`.
- **Frontend Assets (`static/`):**
  - `static/libs/html5-qrcode.min.js` — bundled locally!
  - `static/vendors/pdfmake/`, `bootstrap-5.3.3`, `bootstrap-icons`.
  - **Absent:** `JsBarcode`, `QuaggaJS`, `@zxing/browser`, `qz-tray`.

### 1.3 Implemented Views, APIs & Services
- **Commerce Product Master & Units (`commerce/views.py`, `commerce/forms.py`, `commerce/views_bulk.py`):**
  - `generate_unique_sku()` (`L92–97`): random `SKU` + 6 chars.
  - `add_product` (`L1074`), `product_list` (`L1121`, searches `sku__icontains`), `product_detail` (`L1185`), `product_edit` (`L1230`), `product_delete` (`L1299`), `product_bulk_upload` (`views_bulk.py:245`), `unit_conversion_*` (`L4537–4672`).
- **Barcode Lookup API (`commerce/urls.py:52`, `commerce/views.py:4681–4736`):**
  - `GET /commerce/sales/voucher/api/barcode-lookup/?barcode=...` — searches `commerce.Product` by `sku__iexact`, `id`, `sku__icontains`, `name__icontains` scoped to `owner=request.user` (or unfiltered for staff). Returns JSON with `"barcode": product.sku`.
- **Sales Voucher Quick Create (`commerce/templates/commerce/sales_voucher_quick_create.html`):**
  - Manual/Scanner toggle (`F4`), `#barcodeScannerInput` (`Enter`/`Tab`), API lookup + duplicate line auto-qty increment, low-stock alert, WebAudio `playBeep()`, Scanner Settings modal.
- **POS Terminal (`pos/views.py`, `pos/services/pos_engine.py`, `templates/pos/terminal.html`, `static/js/pos_terminal.js`):**
  - `#barcode-input` (`Enter`/`Tab`), Auto-Add toggle, `scanOrSearch()`, WebAudio beep, Web Serial hardware dialog, browser `BarcodeDetector` camera modal, popup HTML `printReceipt()`, `/api/v1/pos/catalog/`, `/api/v1/pos/checkout/`.
- **Self-Checkout Kiosk (`selfcheckout/views.py`, `selfcheckout/services.py`, `selfcheckout/templates/selfcheckout/kiosk.html`):**
  - `html5-qrcode.min.js` live camera scan (`L15, L1525–1533`), `add_scan` (`sku__iexact`, `name__iexact`, `id`), iframe receipt `print()`.
- **Printer Rendering Engine (`printer_config/services/template_renderer.py` & `printer_config/views.py`):**
  - Working in-memory PNG data URI generators for `qrcode` (`L52–65`) and `python-barcode` `Code128` (`L68–78`), `@page` sizes (`A4`, `A5`, `58mm`, `80mm`, `custom`), exposed at `/api/v1/printers/engine/render/`.
- **PDF Invoice/Voucher Export:** `xhtml2pdf` wrappers (`commerce/views.py:210, 3205, 3577`; `core_settings/pdf_unicode_engine.py`).

### 1.4 Reusable Internal Components
- `printer_config/services/template_renderer.py` (`_generate_qr_data_uri`, `_generate_barcode_data_uri`, `@page` custom CSS generator).
- `accounts/utils.py:render_to_pdf_bytes` + `core_settings/pdf_unicode_engine.py`.
- `static/libs/html5-qrcode.min.js`.
- `core/services/identity_service.py` (`CentralIdentityService`).
- `procurement.ProductUnit` & `procurement.ProductBatch`.

---

## 2. Partially Implemented Features

1. **Thermal & Hardware Printing:** Config tables + `@page` `58mm`/`80mm` templates exist in `printer_config`, **but** zero ESC/POS/USB/Bluetooth/CUPS raw print driver exists (`pos_engine.py:314–342` explicitly notes `"hardware_direct_escpos_available": False`, `printer_engine.py:92–94` simulates test print). `pos_terminal.js` `printReceipt()` ignores selected `printerType` (`58mm`/`80mm`/`a4`) and hardcodes 280px HTML popup.
2. **Camera Scanning:** `html5-qrcode.min.js` works in `selfcheckout/kiosk.html`, whereas `pos_terminal.js:947–991` relies solely on Chromium's `BarcodeDetector` (unavailable on Firefox/Safari).
3. **Core Settings Barcode/Label Keys:** `core_settings/services.py:182–219` defines `barcode_rules`, `label_printing`, `barcode_label_layout`, `bulk_label_print`, `camera_scan`, `fast_scan`, `auto_add_on_scan`, `scan_to_cart`, with no UI/label renderer connected.
4. **Offline QR Generation:** `printer_config` generates offline Python QR/Code128 PNGs, while `pos_terminal.js:820` & `kiosk.html:1161,1500` still call external `https://api.qrserver.com/v1/create-qr-code/` (and Quick Pay in `sales_voucher_quick_create.html:333–347` shows a dummy SVG).
5. **Catalog Split (`commerce.Product` vs `products.Product`):** Only `products.Product` has a `barcode` column (without `owner`), while ERP/Billing/Procurement exclusively run on `commerce.Product` (which only has `sku`).

---

## 3. Missing Features

1. Tenant-scoped `barcode` & `barcode_type` storage + variant/unit/pack-size barcode mapping for `commerce.Product`.
2. Automatic unique barcode generator (EAN-13 check-digit / Code 128) preserving existing vendor barcodes.
3. Single, Multi-Select, and Batch/GRN Barcode Label generation, print preview, configurable dimensions (50x25mm, 38x25mm, A4 sticker sheets), and PDF export (`PrintDocumentType` lacks `label`).
4. Barcode input/lookup/preview/print actions on `add_product.html`, `edit_product.html`, `product_detail.html`, `product_list.html`, `grn_create.html`, `purchase_order_create.html`, `batch_detail.html`, `batch_list.html`.
5. `BarcodeChangeAudit` trail & historical transaction barcode snapshot protection.
6. Dedicated automated tests for `barcode_lookup_api`, `scanner_config`, `printer_config`, label printing, and POS catalog/checkout barcode resolution.

---

## 4. Broken or Disconnected Integrations

1. **`commerce/views.py:4702` (`SupplierProductAlias.alias_code`):** Queries non-existent `alias_code` field (`FieldError` silently caught at `L4705`).
2. **`commerce/views.py:4740–4794` (`scanner_billing_settings_api`):** Uses 10 `SettingDefinition` keys missing from `core_settings/services.py` `SETTINGS_REGISTRY`.
3. **`commerce/templates/commerce/add_order.html:255` & `add_order_enhanced.js:16–20, 365`:** Populates `data-barcode` from non-existent `prod.barcode` (always `""`), aborts event binding when PC Busy mode (`busy-order-pc`) is active, and stops scanner on a fresh `new Html5Qrcode("scanner")` instance.
4. **`pos_terminal.js:417` -> `/api/v1/pos/checkout/` ID Mismatch:** Barcode lookup returns `commerce.Product.id`, while `pos/views.py:363` queries `products.Product.objects.filter(id=...)`, risking wrong-product selection or `400 Product not found`.
5. **`static/js/scanner.js` Unmounted & Unscoped:** Not loaded by any template; calls non-existent `/api/v1/pos/hold/` and omits `X-CSRFToken`.
6. **`selfcheckout/views.py:482–488`:** Non-cash `pay` branch references undefined `invoice` and non-existent `session.order`.
7. **Security / Tenant-Scoping Gaps:** Unfiltered `.all()` querysets in `scanner_config/views.py:8–22` and `pos/views.py:55–96`; global unscoped `products.Product` catalog (`pos/views.py:225`); missing ownership checks in `pos_cash_movement_api` (`L865`) / `pos_customer_display_update_api` (`L935`); missing `@login_required` on `commerce/views.py:1230` (`product_edit`) and `L1299` (`product_delete`).
