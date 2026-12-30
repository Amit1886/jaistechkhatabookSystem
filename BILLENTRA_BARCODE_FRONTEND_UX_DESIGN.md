# BILLENTRA — BEGINNER-FRIENDLY HINDI/HINGLISH BARCODE FRONTEND UX DESIGN

**Project:** JaisTech ERP / Billentra  
**Audience:** Shopkeepers & Billing Staff with Limited Computer Knowledge  
**Reused Pages (Zero Global Redesign):**
- Product Add/Edit/Detail/List (`commerce/templates/commerce/add_product.html`, `product_edit.html`, `product_detail.html`, `product_list.html`)
- POS Terminal (`templates/pos/terminal.html`)
- Add Order / Sales Voucher (`commerce/templates/commerce/add_order.html`, `sales_voucher_quick_create.html`)
- Batches / GRN (`procurement/templates/procurement/batch_detail.html`, `grn_detail.html`)

---

## 1. Plain-Language Hinglish Action Flows (6 Core Shopkeeper Workflows)

| # | Shopkeeper Goal | Primary UI Button / Control (Exact Hinglish Label) | Behavior & Safeguards |
|---|---|---|---|
| 1 | **Product manually जोड़ें** (Bina barcode ke bhi product save karein) | **"Product Save Karein"** (Barcode field labeled `"Barcode (Optional — Agar nahi hai toh khali chhodein)"`) | Manual save works 100% smoothly with empty barcode; never forces scanner usage. Helper note: *"Bina barcode ke bhi product ban sakta hai — aap baad mein 'Barcode Banayein' daba sakte hain."* |
| 2 | **Barcode scan करें** (Product form ya stock search mein) | **"Barcode Scan Karein"** (`bi-upc-scan` + **Camera Icon** button next to Barcode field) | Supports direct USB/Bluetooth HID scan into the field OR opening the local `html5-qrcode` camera popup. If the scanned manufacturer barcode is already assigned to another product, shows inline duplicate alert with a clickable link to the existing product! |
| 3 | **Barcode बनाएं** (Apni dukaan ka naya unique barcode banayein) | **"Naya Barcode Banayein (Auto)"** button inside Product Form & Product Detail | Disabled if product already has an external manufacturer barcode unless user clicks explicit *"Badlein / Replace"* confirmation (*"Pehle se company barcode laga hai — kya aap sach mein naya banana chahte hain?"*). Calls server generator (`EAN-13` internal `200..` or `Code128`) and displays instant live barcode preview card with readable Name, MRP/Price, and SKU. |
| 4 | **Label print करें** (Single, Multiple Selected, ya Batch label) | **"Label Print Karein"** (on Product Detail, Bulk Toolbar in Product List, & Batch Detail) | Opens compact **Print Label Modal** with shopkeeper-friendly options: **Label Size** (`Chhota Thermal Sticker 38x25mm`, `Medium Sticker 50x25mm`, `A4 40-Sticker Sheet`), **Kitne Stickers Chahiye (Copies)**, Toggles (`Price / MRP dikhayein`, `Dukaan ka naam dikhayein`, `Expiry/Batch dikhayein`), Live Preview SVG/PNG, and **"Print Preview / PDF Download"**. |
| 5 | **POS में scan करें** (Fatafat counter billing) | Top persistent **"POS mein Scan Karein (F2 / F4)"** bar + Camera icon inside POS Terminal | Single scan adds item (with confirmation beep & green row flash). Re-scanning the same packet smoothly increments qty (`1 -> 2 -> 3`). Unknown code shows clear non-blocking toast (`"Yeh barcode mila nahi"`) with quick button for authorized managers to create/map it without losing the current cart! |
| 6 | **Order में scan करें** (Purchase/Sales Add Order inline scanning) | Sticky **"Order mein Item Scan Karein"** strip right above Order Line Items | Inline scan fills existing `Add Order` row cleanly **without reloading page**, preserving existing price, unit, tax, and discount math. Pauses automatically while user types in Customer/Party/Notes/Discount fields so typing never breaks. |

---

## 2. Explicit UI States (All Screens)

| State | Visual Indicator & Hindi/Hinglish Copy | Behavior |
|---|---|---|
| **Idle** | Soft blue helper strip: *"Scanner ready hai — product par laser maarein ya Camera button dabayein."* | Focus stays free on manual forms; scanner strip ready on F4/click. |
| **Loading (Lookup / Generate / PDF)** | Inline spinner inside scan box / modal button (`"Barcode check ho raha hai..."` / `"Stickers taiyaar ho rahe hain..."`). | Submit buttons disabled cleanly during async call; no double additions or duplicate PDFs. |
| **Validation Error** | Inline red border + clear guidance (`"EAN-13 barcode 13 ank ka hona chahiye (abhi 12 ank hain). Kripya dobara scan karein."`). | Preserves all other form values; clears cleanly on edit. |
| **Success** | Crisp green toast + subtle optional beep + brief row highlight (`"Added: Tata Salt 1kg (Qty: 2)"` / `"Naya Barcode BAN GAYA ✓"`). | Cursor returns silently to scan box in Scan Mode so multi-item billing flows rapidly. |
| **Duplicate Barcode Detected** | Yellow/Red warning card linking to colliding item: *"Yeh barcode pehle se '[Product Name — SKU]' par laga hai!"* + clickable `[Product Dekhein]` link (`data-detail-url`). | Blocks duplicate save atomically; never creates duplicate SKU/Product. |
| **Unknown Barcode** | Orange toast (`"Barcode '8901234567890' system mein nahi mila"`) + subtle error tone (never crashes cart). | Optional *"Is Code se Naya Item Banayein"* action (permission-checked) — never auto-creates blindly. |
| **Inactive / Band Item** | Warning banner (`"Yeh item 'Band / Inactive' mark hai — pehle Product page se Chalu karein."`). | Blocks billing accident cleanly. |

---

## 3. Responsive Breakpoints (Desktop / Tablet / Mobile)

- **Desktop (`1440x900`):** Side-by-side layout: Order/POS grid on left/main, Quick Scan bar pinned cleanly at top right with F4 shortcut badge; Label Preview Modal displays crisp actual-proportion sticker preview + print sheet grid selector.
- **Tablet (`768x1024`):** Two-row responsive header (`Scan Box` + larger `48px` touch-friendly **Camera Scan** and **Print Label** buttons); Bluetooth HID *"Hide Soft Keyboard (`inputmode=none`)"* switch easily reachable.
- **Mobile (`390x844`):** Full-width sticky top scan bar (`#barcodeScannerInput` + high-contrast **Camera** icon button); single-column stacked Product Label Preview cards with large `Download PDF / Print` buttons, horizontal overflow strictly `0` (`scrollWidth <= innerWidth`).
