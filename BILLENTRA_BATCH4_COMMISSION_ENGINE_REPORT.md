# BILLENTRA BATCH 4 — COMMISSION ENGINE REPORT

- **Engine (`commission/partner_service.py`):**
  - `calculate_partner_commission`: Pure `Decimal` percentage and fixed-amount commission calculation.
  - Excludes cancelled, unposted, and zero-net-sales-after-return transactions.
  - Never fabricates commission rates (raises `ValueError` if `rate_or_amount` is `None`).
  - Supports optional `max_commission` cap.
  - `approve_commission_payout`: Enforces Segregation of Duties (creator != approver) and idempotency key deduplication.