# BILLENTRA — POS, ADD ORDER & REAL-TIME SCANNER INTEGRATION DESIGN

**Project:** JaisTech ERP / Billentra  
**Phase / Status:** Read-Only Architecture & Integration Design  
**Reused Assets:** `templates/pos/terminal.html`, `static/js/pos_terminal.js`, `commerce/templates/commerce/add_order.html`, `commerce/templates/commerce/sales_voucher_quick_create.html`, `static/js/add_order_pc_busy.js`, `static/libs/html5-qrcode.min.js`, `commerce/views.py:barcode_lookup_api`

---

## 1. Real-Time Hardware & Camera Scanner Behavior

### 1.1 Supported Hardware & Compatibility Matrix
| Scanner Type | Observed Support Today | Reliability Design (Shared `BillentraScannerController`) |
|---|---|---|
| **USB Keyboard-Wedge (`usb_hid`, Laser/CCD)** | Works in `#barcodeScannerInput` (`sales_voucher_quick_create.html:702`) and `#barcode-input` (`pos_terminal.js:1051`) via `Enter`/`Tab`. | Keystroke-velocity + idle buffer detector (`< 45ms` inter-key gap ending in `Enter` or `Tab`) when focus is **not** inside ordinary editable text fields (`INPUT`, `TEXTAREA`, `SELECT`, `[contenteditable]`), PLUS dedicated `#barcodeScannerInput` box that always accepts paste/scan/Enter. |
| **Bluetooth HID Scanners (Mobile/Tablet/PC)** | Same HID keyboard emulation path; mobile tablets often omit `Tab` and sometimes send slower keystrokes (`40–100ms`) or virtual keyboard popups. | Use dedicated scanner input with `inputmode="none"` toggle option (*"Mobile HID Mode: On-screen Keyboard Hide"*) so Bluetooth scans on Android/iPad do not pop up the software keyboard, plus `Enter` submit + explicit **"Scan / Search"** tap button for non-Enter HID suffixes. |
| **Camera Scanning (`camera`)** | `selfcheckout/kiosk.html:1525` works using bundled `static/libs/html5-qrcode.min.js`; `pos_terminal.js:947` uses Chromium-only `BarcodeDetector`; `add_order_enhanced.js:16` exits early in PC Busy mode (`BG-04`/`BG-06`). | Unify behind local `static/libs/html5-qrcode.min.js` (`Html5Qrcode`) across POS, Add Order, Product Form, and GRN Receive, using native `BarcodeDetector` only when available and clean graceful fallback + HTTPS/camera-permission error messaging in Hinglish. Includes `1.2s` duplicate-frame cooldown so a held camera does not scan the same carton 10 times/second! |

### 1.2 Non-Interference Rule for Ordinary Text Fields
- While typing Customer Name, Notes, Address, GSTIN, Discount, or Rate inside `<input>`/`<textarea>`/`<select>`, **global keystroke capture is paused** so normal manual entry is never interrupted or hijacked.
- Dedicated quick hotkey (`F4` or clicking the top **Scan Box**) returns focus to `#barcodeScannerInput` cleanly.

---

## 2. Unified Product & Unit Resolution Contract

All scan consumers (POS, Add Order, Sales Voucher, Self-Checkout, GRN) query one tenant-scoped resolver (`commerce:voucher_barcode_lookup_api` enhanced cleanly or `/commerce/api/products/resolve-barcode/`):

- **Resolution Priority Order (Exact Tenant Scoped `owner=effective_owner`):**
  1. `ProductBarcode(owner, barcode__iexact=code, is_active=True)` -> resolves exact `Product` + optional `ProductUnit` (auto-selecting pack multiplier e.g. `1 Box = 12 pcs`) + optional `ProductBatch`!
  2. `commerce.Product(owner, barcode__iexact=code)` (checking `is_active`)
  3. `procurement.ProductBatch(owner, batch_code__iexact=code)` -> resolves Product + exact Batch Lot & Expiry!
  4. `commerce.Product(owner, sku__iexact=code)`
  5. `SupplierProduct(owner, supplier_sku__iexact=code)` (for Purchase/GRN context)
  6. Numeric PK (`id=int(code)`) ONLY when strictly matching tenant `owner`.
- **Safe Unknown / Inactive Responses:**
  - Unknown code -> HTTP `200` / `404` JSON `{"status": "not_found", "code": code, "message_hi": "Yeh barcode system mein nahi mila. Kripya barcode check karein ya naya product banayein."}` -> **never auto-creates a product**.
  - Inactive product -> `{"status": "inactive", "message_hi": "Yeh item abhi Band/Inactive hai — bill mein add nahi kiya gaya."}`.

---

## 3. POS Integration (`/pos/ui/`, `pos_terminal.js`, `pos/views.py`)

1. **Fix `commerce.Product` vs `products.Product` ID Mismatch (`BG-01`):**
   - `pos/views.py:catalog` and `pos/views.py:checkout` must enforce active tenant scoping (`owner`) and map scanned `commerce.Product` records accurately (via `sku` / `barcode` bridge or unified product lookup inside `POST /api/v1/pos/checkout/`) so scanned items **never** fail with `400 Product not found` or bill the wrong SKU!
2. **Smooth Quantity & Variant/Unit Behavior:**
   - Scanning a product already in the POS cart increments quantity by `1` (or the matched `ProductUnit` pack multiplier if a box barcode was scanned), recalculates line GST & discounts using existing POS pricing engine, plays subtle WebAudio confirmation chime, and briefly highlights the updated row.
   - Warehouse context (`POSTerminal.warehouse`) determines displayed stock (`commerce.Stock` / `ProductBatch`) and warns immediately if stock is `0` or below minimum threshold without crashing offline mode.
3. **Offline Thermal Receipt QR Fix:**
   - Replace `https://api.qrserver.com/v1/create-qr-code/` calls (`pos_terminal.js:820`, `kiosk.html:1161,1500`) with local generated QR/Code128 data URI (`printer_config/services/template_renderer.py`), and make `printReceipt()` honor configured paper width (`58mm`, `80mm`, or `A4`).

---

## 4. Add Order Integration (`commerce/templates/commerce/add_order.html` & `add_order_pc_busy.js`)

1. **Zero Page Reload Inline Entry:**
   - Add a sticky **Quick Scan Bar** above the order items table (`add_order.html` / `add_order_smooth.html` / `sales_voucher_quick_create.html`), compatible with `add_order_pc_busy.js`.
   - Fix `data-barcode` rendering once `commerce.Product.barcode` is available (keeping `sku` fallback), and remove the PC-Busy early-exit (`add_order_enhanced.js:16-20`) blocking camera modal initialization; track the active `Html5Qrcode` instance properly so stopping/closing never throws.
2. **Preserve Pricing, Unit, Tax & Discount Rules:**
   - On successful scan resolution:
     - If item row with same `(product_id, unit, batch)` already exists in the order grid -> increment `qty` input + trigger existing `recalculateRow()` / GST / Bill Sundry calculation JS functions!
     - Otherwise append/fill the next empty line row with existing product rate, GST %, HSN, and unit selector, preserving manual rate override permissions.
3. **Permissions & Tenant Isolation:**
   - Respect `FeatureGateMiddleware` (`commerce.orders`) and `erp_can_edit` / tenant ownership (`owner`) on both Lookup API and Order submit.
