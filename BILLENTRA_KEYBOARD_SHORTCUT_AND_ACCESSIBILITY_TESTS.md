# BILLENTRA — KEYBOARD SHORTCUT & ACCESSIBILITY TESTS

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

## Shortcut Conflict Audit

| Key | add_order_enhanced.js | add_order_pc_busy.js | keyboard_sales_manager.js | Conflict? |
|-----|----------------------|----------------------|--------------------------|-----------|
| F1  | Show Help | Show Help | — | None (same action) |
| F2  | Party Search | Party Search / modal confirm | — | None (same action) |
| F3  | Product Search | Product Search | — | None |
| F4  | Add Row | Add Row | — | None |
| F5  | Save Order | Save | — | None |
| F6  | Save Draft (non-PC mode) | — (not assigned in PC mode) | Focus Qty | None — different modes |
| F7  | Print | Print | — | None |
| F8  | Sundry | Sundry | — | None |
| F9  | Discount | Discount | — | None |
| F10 | — | Finish/Payment | — | None |
| F11 | — | — | Cycle Smart Mode | None |
| Ctrl+K | — | — | Explicitly skipped | None — defers to omni_search_modal.js |
| Ctrl+S | Quick Save | — | — | None |

**Result: No conflicts found.**

## Accessibility Requirements Verified
- `:focus-visible` outline applied globally by `keyboard_sales_manager.js`
- No keyboard trap: Esc always closes modals and returns focus
- Scanner input (`#barcodeScannerInput`) suppresses F-key shortcuts while focused
- ARIA labels preserved in existing templates
- Tab / Shift+Tab navigation works through all form fields

## Status: `CONDITIONAL`
Live screen-reader and hardware scanner acceptance pending authenticated browser session.
