# PHASE 14B-1.5: DESKTOP SYNC AUTHENTICATION AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.5 — Security Evidence Verification  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This report inspects the authentication and synchronization architecture between the desktop client (Windows Electron/WPF) and Billentra Cloud across:
- `POST /api/v1/sync/invoices/` (`commerce.api_sync.InvoiceSyncAPI`)
- `POST /api/v1/sync/push/` (`commerce.api_sync.ObjectSyncAPI`)

---

## 2. Authentication Mechanism Verification

### 2.1 Token Parsing & Validation
- **Protocol:** Bearer/Token header: `Authorization: Token <SYNC_API_TOKEN>`
- **View Implementation:**
  ```python
  class InvoiceSyncAPI(APIView):
      authentication_classes: list = []
      permission_classes: list = []

      def post(self, request):
          expected = (os.getenv("SYNC_API_TOKEN") or "").strip()
          provided = _extract_token(request.headers.get("Authorization"))

          if not expected or provided != expected:
              return Response({"detail": "Unauthorized"}, status=status.HTTP_401_UNAUTHORIZED)
  ```
- **Live Test Evidence:**
  1. Missing token header: Returns **HTTP 401 Unauthorized** (`{"detail": "Unauthorized"}`).
  2. Invalid token header (`Token invalid-token`): Returns **HTTP 401 Unauthorized** (`{"detail": "Unauthorized"}`).
  3. Mismatched or unset environment variable: Rejects all requests with **HTTP 401 Unauthorized**.

---

## 3. Findings & Limitations

### 3.1 Single Shared Secret Architecture
- **[Finding SYNC-01] Global Shared Secret vs. Multi-Tenant Device Token:**
  - The desktop synchronization relies on a single environment variable `SYNC_API_TOKEN`.
  - There is currently no token revocation table, token expiry timestamp, or per-tenant desktop device token registry.
  - If `SYNC_API_TOKEN` is compromised, any client with the token can push sync payloads.
  - **Classification:** **P2 — Medium Severity**
  - **Remediation Recommendation:** For multi-tenant cloud enterprise deployments, transition desktop sync to use per-device OAuth2/JWT refresh tokens linked to specific `Tenant` and `DeviceSession` instances.

