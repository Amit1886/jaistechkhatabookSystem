# BILLENTRA — UNIVERSAL PRODUCT / ITEM BARCODE SYSTEM ARCHITECTURE DESIGN

**Project:** JaisTech ERP / Billentra  
**Phase / Status:** Read-Only Architecture Design (Pre-Implementation & Pre-Migration)  
**Design Principle:** Reuse `commerce.Product`, `procurement.ProductUnit`, `procurement.ProductBatch`, `printer_config`, `scanner_config`, and `CentralIdentityService` — zero duplicate modules or screens.

---

## 1. Unified Data Architecture & Tenant-Safe Barcode Resolution

### 1.1 Existing Catalog Unification Strategy
Currently, Billentra has an architectural split between `commerce.Product` (used by Purchases, GRN, Inventory, Invoices, Orders, Sales Vouchers, Reorder, Batches) and `products.Product` (used by POS catalog/checkout).
- **Authoritative ERP Item Master:** `commerce.Product` (`commerce/models.py:44`).
- **Unified Lookup & POS Bridge:**
  - Every lookup endpoint (`/commerce/sales/voucher/api/barcode-lookup/`, new `/commerce/api/products/resolve-barcode/`, and `/api/v1/pos/catalog/`) queries the active tenant's `commerce.Product` + related barcode tables first, keeping backward-compatible mapping via `pos.views._commerce_product_for` / `sku` bridge only where legacy `products.Product` rows exist, eliminating the primary-key ID mismatch bug (`BG-01`).

### 1.2 Additive Schema Model (Targeted for Migration Step `11B-5` / Barcode Implementation)
Preserve backward compatibility with existing non-nullable `commerce.Product.sku` (`unique=True`) while unlocking true universal barcode support:

1. **`commerce.Product` Additive Fields:**
   - `barcode = models.CharField(max_length=64, blank=True, null=True, db_index=True)` (nullable so manual products **never** require a barcode; trimmed/normalized).
   - `barcode_type = models.CharField(max_length=16, choices=[("ean13","EAN-13"),("ean8","EAN-8"),("upca","UPC-A"),("code128","Code 128"),("custom","Custom")], default="code128")`
   - `barcode_source = models.CharField(max_length=16, choices=[("manual","Manual"),("manufacturer","Manufacturer/External"),("auto","Auto-Generated")], default="auto")`
   - `is_active = models.BooleanField(default=True, db_index=True)` (soft-deactivation without breaking historical invoices/GL/StockLedger).
   - **Constraint (`UniqueConstraint`):** `UniqueConstraint(fields=["owner", "barcode"], condition=Q(barcode__isnull=False) & ~Q(barcode=""), name="uniq_prod_owner_barcode")` (prevents empty strings colliding, guarantees zero duplicate barcodes within a business/tenant while allowing two different shops to carry the same manufacturer EAN-13!).
2. **Optional Multi-Barcode / Unit / Variant / Alias Table (`commerce.ProductBarcode` or Extending Existing Tables):**
   - `owner` FK -> `User`
   - `product` FK -> `commerce.Product`
   - `product_unit` FK -> `procurement.ProductUnit` (nullable — maps pack/box barcodes e.g., `1 Box (12 pcs)` vs `1 pcs`!)
   - `product_batch` FK -> `procurement.ProductBatch` (nullable — optional lot-specific GS1/batch barcode!)
   - `variant_label` (`CharField(80)`, blank — aligns with `apps.platform.core.models.ProductVariant` concept without duplicating `commerce.Product`)
   - `barcode` (`CharField(64)`, normalized uppercase/digits, unique per `(owner, barcode)`)
   - `barcode_type`, `is_primary`, `is_active`
   - Enables **one item** to resolve both the manufacturer's single-piece EAN-13 and box/carton barcode automatically!
3. **Transaction Snapshot Protection:**
   - Add `scanned_barcode = models.CharField(max_length=64, blank=True, default="")` on `OrderItem`, `SalesVoucherItem`, `GoodsReceiptItem`, `PurchaseItem` so changing/replacing a product barcode later **never mutates historical transaction records**.
4. **`BarcodeAuditLog` (`commerce`):**
   - Records `(owner, product, old_barcode, new_barcode, action [created/generated/updated/deactivated], changed_by, source_screen, created_at)` for full compliance traceability.

---

## 2. Barcode Generation Rules (`BarcodeService`)

Reuses installed `python-barcode==0.15.1` (`Code128`, `EAN13`, `EAN8`, `UPCA`) + `qrcode==8.2` + `pillow==11.3.0`:

1. **Manual Product Creation Never Blocked:** If a shopkeeper enters only Product Name + Price, `barcode` can stay blank (or auto-generate *only* if tenant setting `auto_generate_barcode=True` or user clicks **"Barcode बनाएं / Generate"**).
2. **Preserve External Barcodes:** If the user scans or types a manufacturer EAN-13 / UPC / custom barcode, verify check-digit (for EAN-8/13/UPC-A with clear Hinglish warning if typo), verify tenant uniqueness, and **never silently overwrite** an existing non-empty barcode during edits or CSV imports.
3. **Collision-Free Auto-Generation:**
   - **Internal EAN-13 (`200`–`299` GS1 in-store restricted prefix):** Construct `20` + zero-padded `tenant_id % 1000` (3 digits) + `CentralIdentityService`-style monotonic 7-digit sequence + valid **Modulo-10 GS1 check digit** (`13 digits total`)! Scannable by **every** retail laser, CCD, Bluetooth, and camera scanner globally with zero internet dependency.
   - **Code 128 (`BL-<OWNER>-<SEQ>` or normalized SKU):** Supports alphanumeric SKUs, batch codes (`BATCH-2026-27-00001`), and long internal IDs cleanly using `python-barcode` `Code128`.
   - **Retry on Conflict:** Generation checks `(owner, barcode)` across `Product`, `ProductBarcode`, and `ProductBatch` in an atomic loop (no global cross-tenant SKU collisions on newly generated codes).
4. **SKU Auto-Generation Improvement:** Replace legacy random `SKUxxxxxx` (`commerce/views.py:92`) fallback with collision-free monotonic owner-scoped sequence when blank.

---

## 3. Label Printing Engine Architecture (Reusing `printer_config` + `xhtml2pdf` / `reportlab`)

**Browser/Thermal Compatibility Assessment (Strictly Verified):**
- Server-side Python drivers (`python-escpos`, raw USB/CUPS/Bluetooth daemons) are **NOT installed** (`pos_engine.py:314` confirms `hardware_direct_escpos_available=False`).
- **Safe Universal Print Strategy:** Generate pixel-crisp **HTML/CSS `@page` Print Preview + Print-Ready Vector/PNG PDF** via installed `python-barcode` (base64 PNG/SVG via `ImageWriter`/`SVGWriter`), `qrcode`, `xhtml2pdf`, and `reportlab`. This works identically across:
  - **Direct USB/Bluetooth Thermal Label Printers** (TSP/TSC/Zebra/Xprinter installed via OS printer driver using custom `@page size: 50mm 25mm;` or `38mm 25mm;` / `58mm` roll).
  - **Standard Laser/Inkjet Office Printers** (`A4` 24-up, 40-up, or 65-up pre-cut self-adhesive sticker sheets).
  - **Mobile/Tablet PDF Share & Print** (no external internet calls like `api.qrserver.com`).

### Supported Label Workflows & Presets
1. **Single Product Label (`50x25mm`, `38x25mm`, `50x30mm`, `100x50mm`):**
   - Renders: Business Name (optional), Item Name (truncated safely), Unit / Pack Size (`500g` / `pcs`), MRP / Selling Price (`₹`), Barcode Bars (`Code128` or `EAN-13`), Human-Readable Barcode Digits + `SKU`, Optional GST %.
2. **Multiple Selected Product Labels:**
   - Checkboxes on `commerce/product_list.html` -> **"Print Labels (X Selected)"** -> opens modal/preview letting user enter per-product copy count (e.g., 10 labels for Soap, 5 for Oil) and choose paper template (`Thermal Roll 50x25mm` vs `A4 40-Sticker Sheet`).
3. **Batch / GRN Label Printing (`procurement/batch_detail.html`, `grn_detail.html`):**
   - Prints labels directly from `accepted_quantity` on a GRN or `ProductBatch` (`batch_code`, `batch_number`, `Mfg`, `Expiry Date`, `Product Name`, `MRP`) — zero manual re-typing!
4. **Printer Registration (`printer_config`):**
   - Add `BARCODE_LABEL = "barcode_label"` to `PrintDocumentType` (`11B-5`) + predefined `PrintPaperSize` entries (`label_50x25`, `label_38x25`, `label_a4_40up`, `label_a4_65up`).

---

## 4. Security, Data Integrity & Clickable-Record ERP Alignment

- **Strict Tenant Isolation:** Enforce `owner=request.user` across `barcode_lookup_api`, label generation APIs, `ScannerConfigViewSet`, `ScanEventViewSet`, and `POS*ViewSet` (`BG-02`), fixing missing `@login_required` on `product_edit`/`product_delete` and fixing `pos.views.catalog`.
- **Duplicate & Unknown Barcode Safety:**
  - Scanning an unknown code **never auto-creates** a phantom product silently (`Part E.4`). It shows a crisp Hinglish banner + optional *"Naya Product Banayein (+ Code Prefilled)"* shortcut if the user has create permission.
  - Inactive/archived products (`is_active=False`) return structured `"status": "inactive"` with a clear warning toast instead of adding unbillable stock.
- **Module Mapping (No Duplicate Apps):**
  - **Product / Item Master (`commerce/products/`):** Barcode input, Scan-to-fill, Generate button, Barcode preview card, Print Single/Bulk Label action.
  - **Inventory & Batches (`procurement/batches/`, `commerce/warehouses/`):** Batch/Lot barcode + expiry label print from `batch_detail.html` / `grn_detail.html`.
  - **Purchase & GRN (`procurement/grn_create.html`, `po_detail.html`):** Scan supplier barcode to match/receive lines rapidly and audit discrepancies cleanly.
  - **POS & Add Order:** Covered in detail in [BILLENTRA_BARCODE_POS_ADDORDER_INTEGRATION.md](BILLENTRA_BARCODE_POS_ADDORDER_INTEGRATION.md).
- **Global Clickable-Record UX Preservation:**
  - Every label preview table, scan history log (`ScanEvent`), and batch label row retains clickable entity links (`data-detail-url` -> `commerce:product_detail`, `procurement:batch_detail`, `procurement:grn_detail`), audit timestamps, and barcode change history drawer.
