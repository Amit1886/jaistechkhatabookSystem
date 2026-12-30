# TASK 24869 — Integration Findings & Task 24870 Handover

- **Date**: 2026-12-26

## Prioritized Gaps for Task 24870
| Priority | Module / File | Root Cause | Recommended Fix |
|---|---|---|---|
| **P1** | `commerce/models.py` / `commerce/urls.py` | `credit_note_print`, `debit_note_print`, `return_note_print` routes exist without corresponding `ReturnNote`/`CreditNote`/`DebitNote` models in `commerce/models.py` | Audit actual backing models/ledger entries and wire or deprecate routes |
| **P1** | `khataapp:supplier_outstanding_ledger` | No supplier UAT fixture in `local_ui_uat.sqlite3` | Seed isolated UAT supplier fixture and verify ledger balance |
| **P2** | `commerce:purchase_order_print` / `sales_voucher_detail` | Unentitled ordinary users hit `FeatureGateMiddleware` `302` → `/billing/upgrade/` | Test entitled ordinary-user fixture separately from superuser |
| **P2** | `printer_config/` | Direct Local Printer agent not configured | Keep Browser Printing; add opt-in local agent only when authorized |
| **P3** | Port `8080` | Occupied by external listener | Verify or rebind `8080` only with explicit user authorization |
