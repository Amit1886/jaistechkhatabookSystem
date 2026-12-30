# UNIQUE ID GAP-2: Procurement API Exception Fix

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Base HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Priority:** P0 Security Remediation  
**File Modified:** `procurement/api_views.py`  

---

## 1. Vulnerability Summary (GAP-2)

In `procurement/api_views.py`, cross-tenant ownership checks raised `permissions.PermissionDenied(...)`. Because `PermissionDenied` does not exist in `rest_framework.permissions` (it lives in `rest_framework.exceptions`), any cross-tenant API request triggered an unhandled `AttributeError: module 'rest_framework.permissions' has no attribute 'PermissionDenied'` and returned **HTTP 500 Internal Server Error** instead of **HTTP 403 Forbidden**.

---

## 2. Before vs. After Code

### `procurement/api_views.py`

**Import added (line 9):**
```python
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
```

**Updated raise sites:**
1. `SupplierRetrieveUpdateDestroyAPI.get_object` (line 98):
   - Before: `raise permissions.PermissionDenied("Not allowed.")`
   - After: `raise PermissionDenied("Not allowed.")`
2. `SupplierProductListCreateAPI.perform_create` (line 132):
   - Before: `raise permissions.PermissionDenied("Supplier/Product not in your account.")`
   - After: `raise PermissionDenied("Supplier/Product not in your account.")`
3. `SupplierProductRetrieveUpdateDestroyAPI.get_object` (line 155):
   - Before: `raise permissions.PermissionDenied("Not allowed.")`
   - After: `raise PermissionDenied("Not allowed.")`
4. `SupplierProductRetrieveUpdateDestroyAPI.perform_update` (line 162):
   - Before: `raise permissions.PermissionDenied("Not allowed.")`
   - After: `raise PermissionDenied("Not allowed.")`

---

## 3. Verification Summary

- Cross-tenant `GET` to `/api/suppliers/<pk>/` returns **HTTP 403** with `{"detail":"Not allowed."}`.
- Cross-tenant `GET` to `/api/supplier-products/<pk>/` returns **HTTP 403** with `{"detail":"Not allowed."}`.
- Zero `AttributeError` or `HTTP 500` responses remain in `procurement/api_views.py`.
