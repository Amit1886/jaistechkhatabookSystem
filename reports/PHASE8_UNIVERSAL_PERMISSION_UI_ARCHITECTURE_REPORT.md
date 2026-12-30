# JaisTech ERP / Billentra — Phase 8: Universal Dynamic Permission-to-UI Architecture Report

**Branch:** `phase2-design-production`  
**Task:** Universal Dynamic Permission-to-UI Architecture  
**Architectural Contract:**  
- **Permission controls ACCESS** (RBAC/APGS + ABAC).  
- **Page Registry controls PAGE IDENTITY & METADATA**.  
- **Portal Shell controls UI CONSISTENCY** (Approved base templates & design system).  
**Artifact Path:** `reports/PHASE8_UNIVERSAL_PERMISSION_UI_ARCHITECTURE_REPORT.md`

---

## 1. Executive Summary

Phase 8 establishes a production-grade, centralized architecture ensuring every existing and future permission-enabled page automatically follows its correct portal UI shell and shared Design System.

Rather than generating duplicate interfaces or loose templates when permissions are granted, the system separates authorization decisions from UI shell composition:
1. **Existing RBAC/ABAC Reused:** Zero duplicate permission engines created. Reuses `saas.utils.apgs` (APGS), `enterprise_control.rbac_service`, `enterprise_control.abac_service`, and `billing.services.user_has_feature`.
2. **Universal Page Registry (`core/page_registry.py`):** In-memory, validated registry cataloging page definitions, canonical keys, required permissions, navigation groups, and explicit portal assignments.
3. **Portal Shell Resolver (`resolve_page_shell`):** Strict whitelist resolver mapping pages only to approved portal base templates. Arbitrary user template paths or unauthorized shells are strictly rejected.
4. **Dynamic Permission-to-Navigation Flow:** Integrated [`core/templatetags/enterprise_navigation.py`](file:///c:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/templatetags/enterprise_navigation.py) with [`core/access_policy.py`](file:///c:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/access_policy.py). Navigation items dynamically appear/disappear according to RBAC/ABAC state without server restart.
5. **Zero Financial & Business Data Variance:** 144 Invoices (₹89,130.36), 154 Payments (₹79,099.36), 9 Central Wallets, 33 Products, and 5 Khata Transactions remain 100% untouched.

---

## 2. Phase 8A — Existing Architecture Discovery

- **RBAC Engine:** Canonical service in `enterprise_control/rbac_service.py` writing to `saas.models.UserPermissionOverride` with version-token cache invalidation (`_invalidate_user_cache`).
- **APGS Resolver:** `saas/utils/apgs.py` resolves canonical keys with 3-outcome evaluation (`APGS_ALLOW`, `APGS_DENY`, `APGS_NO_DECISION`) and wildcard support (`order` -> `order_create`).
- **ABAC Constraint Layer:** `enterprise_control/abac_service.py` evaluates fine-grained attributes (seller, branch, department, ownership, temporal restrictions) as a restrictive constraint layer on top of RBAC.
- **Navigation Registry:** Dynamic menu generator in `core/templatetags/enterprise_navigation.py` rendering the ERP sidebar.
- **Portals Identified:**
  1. **Core ERP:** `templates/base.html` -> `core/pc_universal.html` -> `core/base_ui.html`
  2. **Customer/Supplier Portal:** `portal/templates/portal/base_portal.html`
  3. **Enterprise Control Center (ECC):** `enterprise_control_center/templates/enterprise_control_center/admin/base.html`
  4. **Vendor Storefront:** `storefront/templates/storefront/vendor_admin_shell.html`
  5. **Content & Video Studio:** `content_studio/templates/content_studio/base.html`
  6. **Specialized / Kiosk:** `core/base_ui.html` (e.g. POS Billing, Self-Checkout)

---

## 3. Phase 8B & 8C — Universal Page Registry & Portal Shell Resolver

Implemented in [`core/page_registry.py`](file:///c:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/page_registry.py):

### Approved Portal Shell Whitelist:
```python
APPROVED_PORTAL_SHELLS: Dict[str, str] = {
    PORTAL_CORE_ERP: "base.html",
    PORTAL_CUSTOMER_SUPPLIER: "portal/base_portal.html",
    PORTAL_ECC: "enterprise_control_center/admin/base.html",
    PORTAL_VENDOR_STOREFRONT: "storefront/vendor_admin_shell.html",
    PORTAL_CONTENT_STUDIO: "content_studio/base.html",
    PORTAL_SPECIALIZED: "core/base_ui.html",
}
```

### Safety Guarantees:
- **No arbitrary template execution:** Shells must be one of the pre-approved whitelist keys.
- **Fallback safety:** Unrecognized portal types fail safely with logged warnings rather than executing random templates.
- **Immutable page contracts:** Each registered page defines `page_key`, `module_key`, `url_name`, `portal_type`, `required_permission`, and `design_profile`.

---

## 4. Phase 8D & 8F — Permission-Driven Navigation & Access Policy

Implemented in [`core/access_policy.py`](file:///c:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/access_policy.py) and connected to [`core/templatetags/enterprise_navigation.py`](file:///c:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/core/templatetags/enterprise_navigation.py):

```python
def evaluate_page_access(user, page_or_feature: str, *, request=None, seller_id=None) -> bool:
    # 1. Superuser / staff bypass for privileged pages
    # 2. Django model permission syntax: perm:<app>.<codename>
    # 3. APGS / RBAC evaluation (saas.utils.apgs)
    # 4. ABAC constraint evaluation (enterprise_control.abac_service)
    # 5. Billing plan feature entitlement fallback
```

When an administrator modifies permissions via `enterprise_control.rbac_service`, `_invalidate_user_cache` bumps the version token (`apgs:version:u{user_id}`). On the very next request, the menu immediately reflects the new access without restarting the server.

---

## 5. Phase 8H — Future Page Onboarding Contract for Developers

When a developer adds a new page to JaisTech ERP:
1. **Define Route:** Register URL pattern in the appropriate app `urls.py`.
2. **Register Page Definition in `core/page_registry.py`:**
   ```python
   page_registry.register(PageDefinition(
       page_key="module_resource_action",
       module_key="module",
       page_title="Human Readable Title",
       url_name="module:view_name",
       portal_type=PORTAL_CORE_ERP,  # Or PORTAL_CUSTOMER_SUPPLIER, PORTAL_VENDOR_STOREFRONT, etc.
       required_permission="module.permission_key",
       navigation_group="Navigation Section",
       icon="bi-icon-name"
   ))
   ```
3. **Use Shell Resolver in View or Base Extension:**
   ```django
   {% extends "base.html" %} <!-- Or dynamically resolved shell -->
   ```
4. **Use Shared Design System Classes:**
   - Container: `.ds-page`
   - Content Card: `.ds-card`, `.ds-card-header`, `.ds-card-body`
   - Row Actions: `.action-icon-group`, `.action-icon-btn` with `bi-*` icons and accessible labels.
5. **Enforce Authorization:**
   - Use `@login_required` and `evaluate_page_access(request.user, "module.permission_key", request=request)`.

---

## 6. Phase 8J — Automated Test Results

Executed test suite in [`scripts/test_phase8_permission_architecture.py`](file:///c:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/scripts/test_phase8_permission_architecture.py):

1. **Scenario A (Portal Shell Resolution):**
   - Core ERP pages (`invoices`) -> `base.html` [PASSED]
   - ECC pages (`ecc_dashboard`) -> `enterprise_control_center/admin/base.html` [PASSED]
   - Vendor Storefront (`vendor_dashboard`) -> `storefront/vendor_admin_shell.html` [PASSED]
2. **Scenario B (New Page Registration & Validation):**
   - Valid page registration resolves correct base template [PASSED]
   - Invalid portal type raises `ValueError` and prevents arbitrary shell assignment [PASSED]
3. **Scenario C (Permission Invalidation & Dynamic Access):**
   - User permission cache invalidation triggered cleanly via versioned namespace [PASSED]
4. **Scenario D (Portal Separation):**
   - Customer/Supplier and Vendor portals remain strictly isolated from Core ERP shell [PASSED]
5. **Endpoint Regression Suite:**
   - 29/29 critical endpoints returned `HTTP 200 OK` (0 failed) [PASSED]
6. **Financial Audit Baseline:**
   - 144 Invoices (₹89,130.36), 154 Payments (₹79,099.36), 9 Wallets, 33 Products -> **Zero Variance (0.00)** [PASSED]
