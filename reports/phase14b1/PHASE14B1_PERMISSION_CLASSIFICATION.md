# PHASE 14B-1: PERMISSION CLASSIFICATION & TARGET ARCHITECTURE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1 — API Security Hardening (RISK-01 Resolution)  
**Status:** Architecture Implemented & Verified  

---

## 1. Problem Statement & Threat Model

In Phase 14A, `RISK-01` identified that `khatapro/settings.py` specified:
```python
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",
    ),
    ...
}
```
Under this setting:
- If a developer authored an API endpoint without explicitly adding `permission_classes = [IsAuthenticated]`, that endpoint would default to public, unrestricted access.
- Any unauthenticated internet user could probe or trigger business actions on unprotected endpoints.

---

## 2. Target Permission Architecture

The target architecture establishes **Secure-by-Default API Governance**:

```
                       [ Incoming API Request ]
                                   |
                     +-------------+-------------+
                     |                           |
            [ Explicit View Perms ]     [ No View Perms Declared ]
                     |                           |
         (Uses view-level class)        (Falls back to Global Default)
          e.g. IsAuthenticated,                  |
               AllowAny,               [ IsAuthenticated ]
               WorkforcePermission               |
                                       +---------+---------+
                                       |                   |
                                (Authenticated)      (Anonymous)
                                       |                   |
                                   [ Allow ]        [ HTTP 401/403 ]
```

### Key Principles Enforced:
1. **Global Default:** All unannotated DRF views default strictly to `rest_framework.permissions.IsAuthenticated`.
2. **Explicit Public Exceptions:** Only legitimately public endpoints (login, OTP start/verify, token exchange, public product catalog, external webhooks) are permitted to declare `AllowAny`.
3. **Tenant & Role Scoping:** Authenticated views apply object-level and QuerySet filtering (`filter(owner=user)` or `filter(tenant=tenant)`) to prevent cross-tenant data access.
4. **Desktop Cloud Sync:** Endpoints using pre-shared shared secret keys (`SYNC_API_TOKEN`) declare explicit empty auth/perms and enforce cryptographic token validation within view handlers.

