# BILLENTRA — SALES VOUCHER KEYBOARD-FIRST UX REPORT

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

## Route
`/commerce/sales/voucher/entry/` and `/commerce/sales/voucher/entry/?party=404`

**View:** `commerce/views.py:sales_voucher_quick_create` (line 2841)
**Template:** `commerce/templates/commerce/sales_voucher_quick_create.html`
**Primary JS Engine:** `static/js/add_order_pc_busy.js` (3151 lines, comprehensive keyboard system)

## Existing Keyboard Infrastructure (Preserved)
The existing `add_order_pc_busy.js` already implements:
- **F1** → Help panel
- **F2** → Party search / modal-context confirm  
- **F3** → Item/product search
- **F4** → Add row
- **F5** → Save/submit
- **F7** → Print
- **F8** → Bill Sundry modal
- **F9** → Discount modal
- **F10** → Focus finish/payment section
- **Esc** → Close modal / clear field
- **Ctrl+Enter** → Save
- **Tab / Shift+Tab** → Field navigation
- **Arrow Up/Down** → Cart row navigation
- Modal-aware routing (shortcuts context-switch correctly when discount/sundry/print modals are open)
- Scanner bar (`#barcodeScannerInput`) with auto-increment duplicate detection and sound feedback

## New Additions (keyboard_sales_manager.js)
- **F6** → Focus Qty on selected/active cart row (not previously assigned in pc_busy)
- **F11** → Cycle Smart Page mode (Beginner → Advanced → Super Advanced)
- **Ctrl+K** explicitly NOT intercepted (defers to `omni_search_modal.js` — no conflict)
- Scanner anti-trigger guard: F-key shortcuts suppressed when `#barcodeScannerInput` is focused
- CSS `:focus-visible` outline for all focusable elements (accessibility)
- Auto-prefill party from `?party=` URL parameter

## Smart Page Integration
- Beginner callout: Hindi/Hinglish shortcut guide
- Advanced mode: exposed billing, pricing and stock details via existing UI
- Super Advanced: permission-gated (staff/superuser only)
- Mode switching does NOT clear cart, customer selection, or entered values

## Party 404 Handling
- View uses `Party.objects.filter(owner=request.user)` — if party 404 is inaccessible/invalid, it is not in the dropdown and is not silently substituted
- `keyboard_sales_manager.js` prefills the party field from `?party=` URL parameter only if that option exists in the dropdown

## Status: `CONDITIONAL`
Live authenticated browser E2E pending (Chrome remote debugging launch blocked in this environment).
