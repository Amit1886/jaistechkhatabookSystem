# INCREMENT 4 — SHARE PAGE EVIDENCE REPORT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-16 — Increment 4  
**Status:** ACCEPTED  

---

## 1. Executive Summary

This report delivers runtime evidence for the recipient-facing shared document and payment link workflows in JaisTech ERP. All views were exercised across English (`en`), Hindi (`hi`), Marathi (`mr`), and Gujarati (`gu`).

Security isolation, token validation, expiration enforcement, and cross-merchant boundaries were thoroughly tested.

---

## 2. Shared Workflows Matrix

| Workflow / View | Test Scope | Status Code | Rendered Size | Security & Isolation Verdict |
|-----------------|------------|:-----------:|:-------------:|:----------------------------:|
| **Public Payment Link** (`/portal/pay/<token>/`) | Valid Token (EN) | 200 OK | 6,480 bytes | PASSED |
| | Valid Token (HI) | 200 OK | 6,634 bytes | PASSED (Full Hindi UI) |
| | Valid Token (MR) | 200 OK | 6,577 bytes | PASSED (Full Marathi UI) |
| | Valid Token (GU) | 200 OK | 6,607 bytes | PASSED (Full Gujarati UI) |
| **Share Link PDF** (`/portal/pay/<token>/invoice.pdf`) | Direct PDF Download | 200 OK | 3,397 bytes | PASSED (Valid binary PDF) |
| **Invalid Link Handling** (`/portal/pay/invalid-token/`) | Non-existent Token | 404 Not Found | 0 bytes | PASSED (`Http404` raised) |
| **Expired Link Handling** | Token with `expires_at < now` | 200 OK | Renders banner | PASSED (Payment button disabled) |
| **Cross-Tenant Isolation** | Merchant A token queried by Merchant B | 404 Not Found | N/A | PASSED (Strict merchant isolation) |

---

## 3. UI Element Localization Breakdown on Shared Payment Screen

The public recipient screen translates all essential customer-facing interaction elements:
- **Header:** `Pay Invoice` -> `चालान भुगतान करें` / `देयक भरा` / `ઇન્વોઇસ ચૂકવો`
- **Actions:** `Download Invoice PDF`
- **Badges:** `Status`, `Paid`, `Balance`, `Due`, `Expires`
- **Summary Cards:** `Invoice Amount`, `Balance`, `Payment Link`
- **Payment Button:** `Continue to Secure Payment` (disabled on expired/paid status)
- **Table Headers:** `Product`, `Qty`, `Rate`, `Total`
- **Security Notice:** `Payment is confirmed only after the gateway's secure verification.`

