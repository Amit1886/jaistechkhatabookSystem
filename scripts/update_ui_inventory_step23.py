p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_UI_INVENTORY.md'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

target = """### Category G: Settings, Team Support & Enterprise
1. **`/settings/` & `/settings/team-support-mapping/` (Routes 41, 72, 84):**
   - Consistent system settings navigation.
2. **`/accounts/team-support/` (Routes 42, 43):**
   - Directory and internal chat views operate under CRM design tokens.
3. **`/enterprise/enterprise-dashboard-hub` (Route 85):**
   - Enterprise multi-unit metrics and controls.

---"""

replacement = """### Category G: Settings, Team Support & Enterprise
1. **`/settings/` & `/settings/team-support-mapping/` (Routes 41, 72, 84):**
   - Consistent system settings navigation.
2. **`/accounts/team-support/` (Routes 42, 43):**
   - Directory and internal chat views operate under CRM design tokens.
3. **`/enterprise/enterprise-dashboard-hub` (Route 85):**
   - Enterprise multi-unit metrics and controls.

### Category H: Vendor Storefront & Product Publishing (Step 23)
1. **Public Storefronts (`/store/<subdomain>/`, `/store/<subdomain>/p/<slug>/`):**
   - Fallback resolution for `/store/demo/` mapped to first active merchant vendor.
   - Strict cross-tenant product isolation: Products belonging to Vendor A raise HTTP 404 when requested under Vendor B's storefront.
   - Public product detail requires active listing (`is_online=True`); draft / unapproved products return HTTP 404.
2. **Vendor Product Management (`/store/<subdomain>/vendor/products/`):**
   - Fully standardized to CRM Dashboard Design System (`.ds-page`, `.ds-card`, `.ds-toolbar`, `.ds-table`, `.ds-table-wrap`).
   - Integrated `.ds-metric-grid` for product statistics.
   - Secure POST deletion with confirmation modal (`vendor-product-delete`).
   - Dedicated Product Detail view (`vendor-product-detail`) and Product Creation wizard (`vendor-product-create`).
3. **Vendor Settings (`/store/<subdomain>/vendor/settings/payments/`, `.../settings/plan/`):**
   - Payment gateway secrets are masked and never exposed in browser HTML in plaintext.
   - Plan page dynamically reflects persisted `Subscription` and `UserProfile.plan` status.

---"""

if target in c:
    c2 = c.replace(target, replacement)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(c2)
    print("SUCCESS")
else:
    print("TARGET NOT FOUND")

