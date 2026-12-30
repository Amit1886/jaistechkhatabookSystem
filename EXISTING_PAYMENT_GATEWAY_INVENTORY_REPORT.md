# BILLENTRA — EXISTING PAYMENT GATEWAY ARCHITECTURAL INVENTORY & AUDIT

**Project Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Active Branch:** `phase2-design-production`  
**Baseline Git HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Execution Timestamp:** 2026-11-15T15:16:30+05:30  
**Audit Purpose:** Comprehensive mapping and preservation of existing payment gateways, models, services, webhooks, settlements, and central wallet integrations before any Step 66 implementation.

---

## 1. EXECUTIVE PRESERVATION DIRECTIVE

In strict compliance with the **CRITICAL EXISTING PAYMENT GATEWAY PRESERVATION RULE**:
1. **Zero New Gateway Modules:** No duplicate payment gateway app, models, or duplicate webhook endpoints were or will be created.
2. **Reuse & Extension:** All functionality must strictly build upon and reuse existing models in `payments`, `wallet`, `commerce`, `storefront`, and `billing`.
3. **Zero Data Mutation:** All existing 155 commercial payments, 80 central payment transactions, 67 wallet recharge orders, and 544 wallet transactions are preserved without modification.
4. **Credential & Environment Preservation:** Existing test/live configuration keys in `TenantPaymentGatewayConfig` and `settings.py` remain untouched.
5. **Fresh Database Backup:** Taken prior to audit at `_appdata\backups\db_payment_audit_prestart_20261115_151240.sqlite3` (20,914,176 bytes).

---

## 2. EXISTING PAYMENT GATEWAY PROVIDERS REGISTRY

The platform already maintains an authoritative global registry in the `payments` application via `PaymentGatewayProvider`:

| Provider Code | Display Name | Category | Status | Supported Payment Methods |
|---|---|---|---|---|
| `razorpay` | Razorpay | `aggregator` | **Enabled & Active** | UPI, Cards, NetBanking, Wallets |
| `phonepe` | PhonePe | `upi_only` | **Enabled & Active** | UPI, QR, PhonePe Wallet |
| `paytm` | Paytm | `aggregator` | **Enabled & Active** | UPI, Wallet, NetBanking |
| `payu` | PayU | `aggregator` | **Enabled & Active** | Cards, NetBanking, UPI |
| `cashfree` | Cashfree | `aggregator` | **Enabled & Active** | Auto-collect, UPI, Cards |

- **Adapter Implementation:** Found in `payments/services/adapters/`:
  - `RazorpayAdapter` (`payments/services/adapters/razorpay_adapter.py`)
  - `PhonePeAdapter` (`payments/services/adapters/phonepe_adapter.py`)
  - `PaytmAdapter` (`payments/services/adapters/paytm_adapter.py`)
  - `PayUAdapter` (`payments/services/adapters/payu_adapter.py`)
  - `CashfreeAdapter` (`payments/services/adapters/cashfree_adapter.py`)
  - Shared base class: `BasePaymentGatewayAdapter` with abstract methods: `test_credentials()`, `create_order()`, `verify_payment()`, `fetch_payment()`, `create_refund()`.

---

## 3. MULTI-TENANT CONFIGURATION ARCHITECTURE

Multi-tenant payment configuration is governed by `payments.TenantPaymentGatewayConfig`:
- **Current Configured Records:** 7 active tenant configurations across tenants (`Tenant A Corp`, `Tenant B Corp`, `Step50_1 Alpha Tenant`).
- **Isolation Mechanism:** Scoped by `tenant=models.ForeignKey("platform_identity.Tenant")` with environment separation (`test` vs `live`) and `is_live_selected` boolean switch.
- **Credential Storage:** `encrypted_credentials` stored via AES encryption in `payments/services/crypto.py`.

---

## 4. PAYMENT MODELS ACROSS THE SYSTEM

The audit identified 8 key payment and transaction models across the codebase:

1. **`payments.PaymentTransaction` (80 records):**
   - Core central payment transaction model tracking gateway order IDs, provider payment IDs, signatures, amounts, statuses (`pending`, `success`, `failed`, `refunded`), and user/invoice links.
2. **`wallet.WalletRechargeOrder` (67 records):**
   - Direct gateway integration for central wallet funding. Tracks `gateway_provider`, `gateway_order_id`, `gateway_payment_id`, `gateway_signature`, and `total_amount_paise`.
3. **`wallet.WalletTransaction` (544 records):**
   - Authoritative ledger of all wallet inflows and outflows, storing integer `amount_paise`, `balance_before_paise`, and `balance_after_paise`.
4. **`commerce.Payment` (155 records):**
   - ERP invoice payment records tracking payments against commercial orders and linked to bank reconciliation.
5. **`storefront.StorePaymentAttempt` (7 records) & `storefront.StoreSettlement` (5 records):**
   - Multi-vendor e-commerce checkout and settlement tracking platform commission vs vendor payouts.
6. **`payments.PaymentWebhookEventLog` (7 records):**
   - Webhook idempotency and audit logs tracking raw payloads, signatures, and event IDs.
7. **`billing.PaymentGateway` (2 records):**
   - SaaS plan subscription checkout gateway configuration.
8. **`bank_import.BankPaymentInitiation` (0 records):**
   - Corporate banking direct payout initiation model supporting maker-checker workflows.

---

## 5. EXISTING PAYMENT URL ROUTES & WEBHOOKS

Mapped in `payments/urls.py`, `commerce/urls.py`, `storefront/urls.py`, and `wallet/urls.py`:

- **Universal Multi-Tenant Checkout:**
  - `POST /payments/checkout/` (`payments:api-initiate-checkout`)
  - `GET /payments/gateways/available/` (`payments:api-gateways-available`)
  - `GET /payments/transactions/<id>/status/` (`payments:api-transaction-status`)
- **Universal Multi-Tenant Webhook:**
  - `POST /payments/gateway/webhook/<str:webhook_token>/` (`payments:tenant-gateway-webhook`)
- **Legacy Razorpay Webhook:**
  - `POST /payments/razorpay/webhook/<int:vendor_id>/` (`payments:payments-razorpay-webhook`)
- **Storefront Payment Gateway Checkout:**
  - `/store/checkout/payment/` (`storefront:store_payment`)
- **POS / Self-Checkout Payment Gateway:**
  - `/pos/payment/` and `/selfcheckout/payment/`

---

## 6. WALLET & SETTLEMENT INTEGRATION

- **Central Wallet Service:** `wallet/services.py` provides:
  - `credit_wallet(wallet, amount, service_code, reference, description)`
  - `debit_wallet(wallet, amount, service_code, reference, description)`
  - Recharges update integer paise balances atomically.
- **Storefront Settlement Flow:** `payments/services/settlement.py` and `storefront.models.StoreSettlement`:
  - Splits customer checkout payments into vendor payout and platform commission.
  - Automatically credits the vendor's wallet upon order fulfillment.

---

## 7. FINANCIAL INVARIANT AUDIT BEFORE IMPLEMENTATION

Confirmed via `scripts/step53_financial_audit.py`:
- Invoices: **144** (Amount: ₹89,130.36) — *100% Intact*
- Commerce Payments: **155** (Amount: ₹79,156.36) — *100% Intact*
- Central Wallets: **9** (Shadab Balance: ₹8,663.80) — *100% Intact*
- Inventory: **33 Products, 100 Units** — *100% Intact*
- Sales Voucher #9: **₹20.00** — *100% Intact*
- General Ledger Trial Balance: **₹152,767.72 Debit == ₹152,767.72 Credit** — *100% Balanced*

---

## 8. INTEGRATION ROADMAP FOR STEP 66

To ensure **ZERO DUPLICATION** and seamless integration into the Central Integration Hub:
1. **Reuse `payments.services.adapters`:** Connect existing adapters (`RazorpayAdapter`, `PhonePeAdapter`, `PaytmAdapter`, `PayUAdapter`, `CashfreeAdapter`) to the Central Integration Hub interface.
2. **Preserve Webhook Router:** Keep `/payments/gateway/webhook/<token>/` as the authoritative webhook entrypoint.
3. **No Database Migrations for Gateways Needed:** The database schema already completely accommodates all 5 major Indian payment gateways.
4. **Idempotency Guarantee:** Continue utilizing `PaymentWebhookEventLog` to reject duplicate payment webhook deliveries.

