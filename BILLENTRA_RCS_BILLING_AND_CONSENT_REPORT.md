# Billentra RCS Billing and Consent Report

Date: 2026-11-30 (Asia/Kolkata)  
Status: **CONDITIONAL**

## Separation controls

- Cash wallet: unchanged; RCS Hub code does not call wallet debit/credit/refund services.
- SMS credits: unchanged; RCS models/services do not call `SMSWallet` or `SMSWalletTransaction`.
- RCS: `RCSUsageRecord` is a dedicated tenant/message/provider/rate-snapshot record and has no cash/SMS fallback.
- Provider invoices/charges: not implemented. No illustrative `wallet.rcs_pricing` rate is activated by the Hub.

## Consent and fallback

- `RCSConsent` is tenant + recipient hash + channel + purpose scoped and records opt-in/stopped/evidence/auditor.
- `can_fallback_to_sms()` requires a separate active SMS consent in addition to non-stopped RCS consent; it only evaluates policy and does not send SMS.
- Tested: RCS fallback restriction passed in `RCSFoundationTests.test_sms_fallback_requires_separate_sms_consent`.

## Billing limitations

Credit purchase, provider invoice ingestion, usage statement, reconciliation, campaign accounting, failed/duplicate charge policy and immutable billing event history must be implemented after provider contract/rate-card approval. No cash wallet, SMS balance or production financial record was changed.
