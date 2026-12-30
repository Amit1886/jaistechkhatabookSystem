# BILLENTRA STEP 33 — INVOICE PRINT 404 ROOT CAUSE

- **URL:** `/commerce/invoices/1/print/`
- **Observed Error:** `No Invoice matches the given query.` (`HTTP 404`)
- **Root Cause (Read-Only `db.sqlite3`):**
  - `Invoice #1` (`INV-DEMO-001`) has `order.owner_id = 5`.
  - Logged-in `admin` user has `id = 2`.
  - `commerce/views.py:invoice_print` enforces `get_object_or_404(Invoice, id=invoice_id, order__owner=request.user)`.
- **Conclusion:** Correct tenant isolation (`EXPECTED 404` when accessed by `admin` `id=2`). Preserved `get_object_or_404` and ownership checks untouched.
