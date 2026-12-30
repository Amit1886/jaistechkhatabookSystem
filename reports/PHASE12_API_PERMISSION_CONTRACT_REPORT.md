# PHASE 12: API PERMISSION CONTRACT REPORT
**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Endpoint:** `/api/permissions/`  
**Date:** November 8, 2026  
**Status:** COMPLETE & VERIFIED (100% PASS)

---

## 1. Executive Summary

This report specifies the authoritative **Frontend-Backend Permission Contract** implemented in `enterprise_control/views.py` at `/api/permissions/`.

The contract provides a single, unified JSON response consumed by web templates, client-side runtime engines, and mobile/POS clients to determine permitted actions, visible modules, and client-side cache validity.

---

## 2. API Contract Specification

### Endpoint Details
- **URL:** `/api/permissions/`
- **Method:** `GET`
- **Authentication:** `IsAuthenticated` (SessionAuthentication, JWTAuthentication, FastAPIAccessTokenAuthentication)
- **Parameters:**
  - `page_key` *(optional, string)*: Target page canonical key (e.g. `invoices`, `products`, `transactions`)
  - `platform` *(optional, string)*: Target platform (default: `web`)

### Request / Response Schema

#### Success Response (`200 OK`)
```json
{
  "status": "success",
  "user": {
    "id": 6,
    "username": "rahul-demo-customer",
    "email": "customer@billentra.com",
    "is_active": true,
    "is_staff": false,
    "is_superuser": false,
    "tenant_id": 1
  },
  "portal_type": "core_erp",
  "page_key": "invoices",
  "module_key": "commerce",
  "page_actions": {
    "view": true,
    "create": false,
    "edit": false,
    "delete": false,
    "export": false,
    "print": false,
    "approve": false
  },
  "permissions": {
    "platform": {
      "web_access": true,
      "app_access": true,
      "pos_access": true,
      "kiosk_access": true,
      "api_access": true
    },
    "billing": {
      "view": true,
      "create": false,
      "edit": false,
      "delete": false,
      "export": false,
      "print": false,
      "approve": false
    }
  },
  "permission_version": 1
}
```

#### Unauthorized Response (`401 / 403`)
```json
{
  "detail": "Authentication credentials were not provided."
}
```

---

## 3. Test Evidence

| Probed Condition | Expected HTTP Code | Verified Payload | Result |
| :--- | :--- | :--- | :--- |
| **Anonymous Request** | `401 Unauthorized` or `403 Forbidden` | `{'detail': 'Authentication credentials were not provided.'}` | **PASS** |
| **Superadmin Request** | `200 OK` | `all page_actions: True`, `permission_version: int` | **PASS** |
| **Normal User Request** | `200 OK` | `view: True`, `create: False`, `edit: False`, `delete: False` | **PASS** |
| **Invalid Page Key Fallback** | `200 OK` | `portal_type: 'core_erp'`, `page_actions: {}`, `permissions: base_perms` | **PASS** |

