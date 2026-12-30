# PHASE 14B-1.5: WEBHOOK SECURITY & IDEMPOTENCY AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.5 — Security Evidence Verification  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This report assesses the cryptographic security, secret management, replay protection, and idempotency guarantees across Billentra's external webhook entrypoints:
1. Razorpay Payment Gateway Webhook (`payments/services/settlement.py`)
2. Shiprocket Logistics Webhook (`storefront/views.py`)
3. Ad Platform Lead Ingestion Webhooks (`crm_webhooks/views.py`)

---

## 2. Webhook Implementation Analysis

### 2.1 Razorpay Payment Webhook
- **Location:** `payments/views.py` & `payments/services/settlement.py`
- **Authentication & Signatures:**
  - Enforces HMAC SHA256 signature verification over raw request body (`request.body`).
  - Secret resolved dynamically per vendor from `VendorPaymentGatewayConfig.config['webhook_secret']`.
  - Missing or mismatched signature: Rejects immediately with **HTTP 400 Bad Request** (`Invalid webhook signature.`).
- **Replay Protection & Idempotency:**
  - Extracts `event_id = request.headers.get("X-Razorpay-Event-Id")` or computes `hashlib.sha256(raw_body).hexdigest()`.
  - Sets `txn.provider_event_id = event_key` inside a `transaction.atomic()` block with `select_for_update()`.
  - Uses `Payment.objects.get_or_create(invoice=invoice, reference=payment_id)` to guarantee that repeated webhook deliveries do not record duplicate payments or double-credit central wallets.
- **Verdict:** **EXCELLENT (Production Ready)**.

### 2.2 Shiprocket Logistics Webhook
- **Location:** `storefront/views.py` (`shiprocket_webhook`)
- **Authentication & Signatures:**
  - Verifies `X-Api-Key`, `X-Shiprocket-Signature`, or `X-Webhook-Secret` against `VendorShippingProviderConfig.config['webhook_secret']`.
  - Missing or mismatched secret: Rejects with **HTTP 400** / **HTTP 401**.
- **Idempotency:**
  - Updates shipment tracking milestones (`AWB`, `status`, `tracking_data`). Safe for repeated deliveries.
- **Verdict:** **SOUND**.

### 2.3 Lead Ingestion Webhook
- **Location:** `crm_webhooks/views.py` (`LeadWebhookView`)
- **Authentication & Signatures:**
  - Verifies `X-Lead-Api-Key` or HMAC SHA256 `X-Lead-Signature` against `LEAD_WEBHOOK_SECRET`.
  - Missing or mismatched credentials: Rejects with **HTTP 401 Unauthorized**.
- **Replay Protection:**
  - Applies cache rate-limiting (120 req/min per company).
  - Deduplicates incoming leads by phone/email inside `ingest_lead()`, preventing duplicate database records upon webhook retries.
- **Verdict:** **SOUND**.

