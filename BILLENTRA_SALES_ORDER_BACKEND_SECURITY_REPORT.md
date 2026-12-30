# BILLENTRA — SALES ORDER BACKEND SECURITY REPORT

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

## Tenant Isolation
- `sales_voucher_quick_create`: `Party.objects.filter(owner=request.user)`, `Product.objects.filter(owner=request.user)` — no cross-tenant data leakage.
- `add_order`: Same pattern — owner-scoped querysets.

## Party 404 Handling
- If `?party=404` resolves to a Party not owned by the authenticated user, it is not in the dropdown. The view does NOT silently substitute another party.
- `keyboard_sales_manager.js` only prefills if the option exists in the DOM.

## Pricing & Permission Controls
- Selling below minimum price: enforced by existing server-side validation in `sales_voucher_quick_create` POST handler.
- Discount authorization: existing `pcDiscountModal` only shown to authorized users (view-layer permission check).

## Duplicate Submission Protection
- Existing `pending_order_id` / `dup_action` mechanism in `sales_voucher_quick_create` prevents duplicate invoice creation from repeated POSTs.

## Stock & Financial Posting
- Stock deduction only occurs on invoice posting, not on order save or draft save.
- No stock, GL, or ledger mutation occurs from opening OCR, print, or preview actions.

## Keyboard Module Security
- `keyboard_sales_manager.js` is read-only DOM interaction only — no fetch/AJAX calls, no data mutation.
- Super Advanced mode gated by `request.user.is_staff or is_superuser or allow_super_advanced` in template.
