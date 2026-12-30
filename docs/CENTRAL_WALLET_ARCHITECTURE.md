# Central Wallet System Architecture & Integration Blueprint
**Document Version:** 1.0.0 (Antigravity Step 27)  
**System:** BILLENTRA Antigravity ERP  
**Path:** `docs/CENTRAL_WALLET_ARCHITECTURE.md`

---

## 1. Executive Summary & Existing Ecosystem Audit

Prior to Step 27, the codebase contained disconnected domain-specific wallet and ledger mechanisms:
1. **`wallet` app (`wallet.Wallet`, `wallet.WalletTransaction`):**
   - Stored in `wallet/models.py`.
   - Originally created for simple user storefront balance credits (`balance = DecimalField`).
   - Contained 2 historical records with 5 transactions (storefront settlement source).
2. **`sms_center` app (`sms_center.SMSWallet`, `sms_center.SMSWalletTransaction`, `sms_center.SMSRechargeOrder`):**
   - Unit of account: integer SMS credits (`balance_credits`).
   - Features lazy provisioning, atomic operations, segment estimation, failure refund tracking, and payment package recharge.
3. **`billing` app (`billing.PaymentGateway`, `billing.BillingInvoice`, `billing.Payment`):**
   - Active gateway integrations: Razorpay, Cashfree, UPI, mock gateway with HMAC-SHA256 signature verification and order tracking.
4. **`platform_workforce` (`EmployeeWallet`) & `superapp` (`CustomerWallet`):**
   - Domain-specific wallets for payroll/commissions and mobile B2C customer loyalty respectively.

### Reusability vs Non-Duplication Decision
Rather than creating another redundant wallet app, **the authoritative `wallet` application (`wallet/`) is extended and hardened** to serve as the unified multi-service Central Wallet for all tenants. The `wallet` models are upgraded non-destructively:
- Supporting exact integer paise (`balance_paise: BigIntegerField`) alongside cached decimal representations for full backward compatibility.
- Linking to `WalletTransaction` with strict immutability, `service_code` tagging, unique `idempotency_key`, source actor attribution, and full audit metadata.
- Introducing `WalletRechargeOrder` for prepaid gateway top-ups (UPI, Card, NetBanking).
- Introducing `WalletSettings` for low-balance alerts and spending caps.

---

## 2. Central Wallet Data Model Specification

### 2.1 Logical Capabilities
1. **One Central Wallet per Tenant/User & Currency:**
   - Primary identifier: `user` (or tenant root) + `currency` (default `INR`).
   - Available balance stored with exact integer precision in paise (₹1.00 = 100 paise) preventing floating-point rounding errors.
2. **Immutable Transaction Ledger (`WalletTransaction`):**
   - Ledger entries can **never** be updated or deleted once committed.
   - Entry types: `CREDIT`, `DEBIT`, `REFUND`, `ADJUSTMENT`, `REVERSAL`.
   - Service attribution: `sms`, `whatsapp`, `rcs`, `shiprocket`, `ai`, `voice_ai`, `email`, `recharge`, `system`.
   - Idempotency key: `models.CharField(max_length=120, unique=True, null=True)`.
   - Before and after balances recorded on every transaction line for instant audit reconstruction.
3. **Recharge Order (`WalletRechargeOrder`):**
   - Order number format: `WREC-YYYYMMDDHHMMSS-<RAND>`.
   - Status: `PENDING`, `SUCCESS`, `FAILED`, `CANCELLED`.
   - Base amount, GST tax amount (18%), and total amount all computed in integer paise.
   - Gateway payment ID tracking with idempotent settlement.
4. **Tenant Configuration (`WalletSettings`):**
   - Low-balance threshold (in paise).
   - Low-balance notification email/SMS toggles.
   - Monthly spending limits.

---

## 3. SMS Wallet Safe Compatibility & Interoperability Strategy

1. **Preservation of Existing Records:**
   - Existing `sms_center.SMSWallet` and `SMSWalletTransaction` tables remain 100% active and untouched.
   - Zero destructive operations, zero table drops, zero data deletion.
2. **Reconciliation & Exchange Rate Protocol:**
   - 1 SMS credit is valued at standard rate (e.g., 25 paise / ₹0.25).
   - In Step 27, existing SMS Wallet balances continue functioning independently.
   - A safe bidirectional bridge is provided in `wallet.services`:
     - Tenants can fund their SMS credits directly using their Central Wallet balance.
     - SMS usage can optionally fall back to Central Wallet when SMS credit balance is depleted.
   - No double-crediting occurs: transactions are cross-referenced with exact idempotency keys.

---

## 4. Authoritative Central Service Debit API Interface

The canonical service interface is exposed via `wallet.services`:

```python
# 1. Accessor
get_or_create_central_wallet(user, currency="INR") -> Wallet

# 2. Balance Query
get_wallet_balance(user, currency="INR") -> dict:
    # returns {"balance_paise": int, "balance_rupees": Decimal, "currency": str}

# 3. Authoritative Credit
credit_wallet(
    user,
    amount_paise: int,
    *,
    source: str = "recharge",
    service_code: str = "system",
    reference: str = "",
    idempotency_key: str | None = None,
    description: str = "",
    metadata: dict | None = None,
    created_by=None,
) -> WalletTransaction

# 4. Authoritative Debit (Enforces Balance & Idempotency)
debit_wallet(
    user,
    amount_paise: int,
    *,
    service_code: str,
    service_tx_id: str = "",
    idempotency_key: str,
    description: str = "",
    metadata: dict | None = None,
    created_by=None,
    allow_negative: bool = False,
) -> WalletTransaction

# 5. Authoritative Refund
refund_wallet(
    original_tx: WalletTransaction | str,
    *,
    amount_paise: int | None = None,
    reason: str = "",
    idempotency_key: str | None = None,
    created_by=None,
) -> WalletTransaction

# 6. Authoritative Reversal
reverse_transaction(
    tx_id: int | str,
    *,
    reason: str,
    created_by=None,
) -> WalletTransaction

# 7. Audit & Analytics
get_transaction_history(user, service_code=None, entry_type=None, limit=50) -> QuerySet
get_service_usage_summary(user, from_date=None, to_date=None) -> dict
reconcile_wallet(user) -> dict
```

---

## 5. UI & Navigation Architecture

- Canonical Route: `/billing/wallet/` (`billing:wallet_dashboard` or `wallet:central_dashboard`).
- Design System: CRM Dashboard Design System tokens:
  - Header: `.ds-toolbar` with breadcrumbs and fast action buttons.
  - KPI Metrics: `.ds-metric-grid` (Available Balance, Total Recharged, Total Service Debits, Total Refunds).
  - Add Money Modal & Gateway Checkout: UPI, Cards, NetBanking via configured payment gateways.
  - Tabs / Sections:
    1. Transaction History (with service, date, and status filters).
    2. Service Usage Breakdown (SMS, WhatsApp, Shiprocket, AI, Email).
    3. Recharge History with tax breakdown & downloadable receipts.
    4. Wallet Low-Balance & Notification Settings.

---

## 6. Service Integration: SMS Center (Step 28)

The SMS Center (`sms_center`) is fully integrated with the Central Wallet:
1. **Authoritative Pricing:**
   - Evaluated dynamically against `SMSCreditPackage` Starter Tier: 25 paise per SMS segment (₹0.25).
   - GSM7: 160 chars / segment (153 chars for multipart).
   - UCS-2 (Unicode): 70 chars / segment (67 chars for multipart).
2. **Debit & Refund Lifecycle:**
   - Legacy credits in `SMSWallet` are consumed first (if positive).
   - Once legacy balance is exhausted, the Central Wallet is debited in integer paise via `wallet.services.debit_wallet()` with `service_code="sms"`.
   - On delivery or provider dispatch failure, `refund_sms_credits()` issues an atomic refund via `wallet.services.refund_wallet()` and flags `SMSLog.refund_status="refunded"`.
3. **Recharge Settlement:**
   - All SMS top-up orders (`/settings/sms/recharge/checkout/`) credit the Central Wallet base recharge amount (`base_amount * 100` paise) via `wallet.services.credit_wallet()`.
   - Double-credit to legacy `SMSWallet` is strictly prevented.
4. **Unified Telemetry:**
   - `SMSLog` contains a direct foreign key `wallet_transaction = models.ForeignKey("wallet.WalletTransaction")` linking dispatches to central ledger entries.
   - SMS Center Dashboard (`/settings/sms/`) displays the synchronized Central Wallet balance in rupees alongside real-time estimated capacity.



## 7. Service Integration: WhatsApp Automation & AI (Step 29)

Paid WhatsApp messaging operations are fully integrated with the Central Wallet:
1. **Authoritative Pricing Engine (whatsapp.services.pricing):**
   - **Meta Cloud API (Official):** Category-specific tariffs evaluated in integer paise (Marketing: 82 paise / ₹0.82; Utility: 14 paise / ₹0.14; Authentication: 14 paise / ₹0.14; Service: 35 paise / ₹0.35).
   - **UltraMsg:** Configured per-message rate (15 paise / msg default).
   - **Web Gateway / OpenWA (Self-hosted QR Sessions):** Zero-rate session policy (0 paise / free) with bypass of unnecessary debits.
   - Pricing snapshot preserved in WhatsAppMessage.pricing_snapshot for complete auditability.
2. **Debit & Failure Reimbursement Lifecycle (whatsapp.services.billing):**
   - All outbound call-sites (send_text, send_template, send_document, send_whatsapp_message) resolve the tenant Central Wallet and perform an idempotent pre-dispatch debit with service_code="whatsapp".
   - On provider transport failure, rejection, or delivery failure webhook callback (statuses: [{"status": "failed"}]), atomic single-refund is triggered via efund_wallet(), updating WhatsAppMessage.refund_status="refunded".
3. **Double Debit & Double Refund Prevention:**
   - Transaction idempotency keys (wa_deb_<owner>_<to>_<timestamp>) prevent double charging on retry queues.
   - Database record locks and state transitions strictly block duplicate refunds.
4. **Dashboard & Telemetry:**
   - WhatsApp Dashboard (/ai-tools/whatsapp/dashboard/) displays the synchronized Central Wallet balance in rupees alongside total WhatsApp charges, outbound volumes, and instant top-up links to /billing/wallet/.
   - WhatsAppMessage contains a foreign key to wallet.WalletTransaction linking dispatches directly to the financial ledger.


## 8. Service Integration: RCS Messaging (Step 30)

Rich Communication Services (RCS / Google RBM / Jibe) billing is unified into the Central Wallet:
1. **Implementation Discovery & Safety Contract:**
   - Codebase audit revealed no active Google RBM credentials or live provider gateway.
   - Per safety guidelines, no fake live provider is fabricated. Unconfigured dispatch returns `status="not_configured"` cleanly.
   - A standardized, production-grade billing contract is implemented in `wallet.rcs_pricing` and `wallet.rcs_billing`.
2. **Authoritative RCS Pricing Engine (`wallet.rcs_pricing`):**
   - **Supported Message Types (in integer INR paise):**
     - Basic Text (<160 chars): 20 paise (₹0.20)
     - Single Rich Card: 35 paise (₹0.35)
     - Carousel (multi-card): 50 paise (₹0.50)
     - Rich Media / File delivery: 50 paise (₹0.50)
     - Suggested Replies / Actions: 25 paise (₹0.25)
   - **Approved Zero-Rate Policy:** Supports BYO or promotional free sessions (`force_zero_rate=True`).
   - **Missing-Pricing Rejection:** Unrecognized message types raise `RCSPricingError` preventing ambiguous financial charges.
   - **Pricing Snapshot Immutability:** Emits structured JSON snapshot stored in ledger metadata.
3. **Debit & Failure Reimbursement Lifecycle (`wallet.rcs_billing`):**
   - `bill_outbound_rcs`: Binds tenant Central Wallet, pre-authorizes balance, and executes idempotent debit with `service_code="rcs"`.
   - `refund_rcs_dispatch`: Performs atomic single-reimbursement upon provider rejection or delivery failure callbacks. Strict double-refund protection blocks duplicate refund attempts.
   - `dispatch_rcs_message`: High-level entrypoint verifying provider readiness before triggering billing.
4. **Integration Call-Sites:**
   - `smart_dashboard/services.py:_send_rcs`: Updated to route through `dispatch_rcs_message` and record delivery log status cleanly.
   - `video_studio/views.py`: Updated to query `dispatch_rcs_message` and surface structured failure details without crashes.
