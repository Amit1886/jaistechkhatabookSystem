# BILLENTRA — ADD ORDER KEYBOARD-FIRST UX REPORT

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

## Route
`/commerce/add-order/`

**View:** `commerce/views.py:add_order` (line 1548)  
**Template:** `commerce/templates/commerce/add_order.html`  
**JS engines:** `add_order_pc_busy.js` + `add_order_enhanced.js` + `add_order_search.js` + `voice_accounting.js` + `keyboard_sales_manager.js` (new)

## Existing Keyboard Infrastructure (Preserved)
Same F1–F10 mapping as Sales Voucher (both pages share `add_order_pc_busy.js`).

Additional in `add_order_enhanced.js`:
- F4 → Add Row  
- F5 → Save Order  
- F6 → Save Draft  
- F7 → Print  
- Ctrl+S → Quick Save  
- html5-qrcode camera scanner (`libs/html5-qrcode.min.js`) for QR/barcode camera scanning

> Note: `add_order_enhanced.js` runs only when `window.__ADD_ORDER_PC_BUSY__` is NOT set, preventing duplicate listeners.

## New Additions
- **F6 (pc_busy mode)** → Focus Qty on active cart row via `keyboard_sales_manager.js` (F6 was "Save Draft" only in `add_order_enhanced.js` non-pc mode — no conflict in pc mode)
- **F11** → Cycle Smart Page mode
- Smart Page header + Beginner Hindi/Hinglish callout
- Scanner anti-trigger guard

## Status: `CONDITIONAL`
Live authenticated browser E2E pending.
