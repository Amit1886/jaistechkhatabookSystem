# PHASE 14B-1.7: AUTHENTICATION COMPATIBILITY AUDIT REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.7 — Independent GAP-01 Acceptance Audit  
**Target View:** `commerce.views.api_orders_live_feed`  
**Target Route:** `GET /api/orders/live-feed/`  
**Audit Date:** 2026-11-11  

---

## 1. Executive Summary

As part of the independent acceptance verification of the `GAP-01` remediation (Phase 14B-1.6), this audit examines the authentication mechanisms, headers, and protocol behaviors of `GET /api/orders/live-feed/` across different client profiles:
1. Browser sessions (interactive ERP dashboard user)
2. Anonymous browser navigations
3. Headless / REST API clients requesting JSON (`Accept: application/json`)
4. AJAX / Fetch polling clients (`X-Requested-With: XMLHttpRequest`)
5. Token / API-key clients

---

## 2. Authentication Mechanism Architecture

`api_orders_live_feed` is decorated with Django's built-in `@login_required` and `@require_GET` decorators:
```python
@login_required
@require_GET
def api_orders_live_feed(request):
    ...
```

### 2.1 Behavior by Client Type

| Client Profile | Request Headers | Request State | Actual HTTP Response | Status Code | Analysis / Verdict |
|---|---|---|---|---|---|
| **Interactive Browser (Unauthenticated)** | Standard browser headers | Anonymous (`AnonymousUser`) | `HTTP 302 Found` to `/accounts/login/?next=/api/orders/live-feed/` | 302 | **Standard Django Behavior**: Seamlessly guides users to authentication portal. |
| **Dashboard Polling JS (Authenticated)** | `fetch('/api/orders/live-feed/')` with session cookie | Authenticated Session | `HTTP 200 OK` with JSON payload | 200 | **Verified Fully Functional**: Dashboard card timer poll operates seamlessly without 302 or auth failure. |
| **Anonymous REST / JSON Client** | `Accept: application/json` | Anonymous | `HTTP 302 Found` to `/accounts/login/?next=...` | 302 | **Accepted with Condition**: A strict RESTful API standard expects `HTTP 401 Unauthorized` with JSON error payload `{ "detail": "Authentication credentials were not provided." }`. However, because this endpoint is a Django function-based view primarily built for the internal ERP dashboard (`dashboard_order_cards.html`), standard `@login_required` redirection is structurally safe and prevents unauthorized information leakage. |
| **Anonymous AJAX Client** | `X-Requested-With: XMLHttpRequest` | Anonymous | `HTTP 302 Found` to `/accounts/login/?next=...` | 302 | Safe; no data is disclosed. |
| **Authenticated Session Client** | Standard Cookie `sessionid=...` | Authenticated | `HTTP 200 OK` with JSON payload | 200 | Expected behavior. |

---

## 3. Findings & Recommendation

1. **Information Leakage Prevented**: Anonymous requests are completely barred from reaching the database query or calculating aggregate sales. No WhatsApp order, customer phone number, or sales figure is returned to unauthenticated actors.
2. **Dashboard Compatibility**: `dashboard_order_cards.html` uses relative URL `fetch('/api/orders/live-feed/')` within the authenticated operator session. Because the session cookie is passed, it consistently receives `HTTP 200 OK`.
3. **Architectural Condition**: In future phases (e.g., Phase 14B-2 or mobile API standardization), if `/api/orders/live-feed/` is adopted by external Flutter/mobile clients without browser session cookies, it should either be ported to a DRF `APIView` or wrapped with a JSON-aware 401 decorator. For the current web ERP scope, the security requirement is fully satisfied.

