p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_UI_INVENTORY.md'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

target = """### Category H: Vendor Storefront & Product Publishing (Step 23)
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

replacement = """### Category H: Vendor Storefront & Product Publishing (Step 23)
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

### Category I: Settings, Enterprise Dashboard, Team Support & Plan Management (Step 24)
1. **Settings Hub (`/settings/`, `/settings/center/`):**
   - Fully standardized to CRM Dashboard Design System (`.ds-page`, `.ds-card`, `.ds-toolbar`, `.ds-metric-grid`).
   - `/settings/`: Brand configuration, visual UI theme customization, and plan permissions overview. Resolved redirect to `core_settings:dashboard`.
   - `/settings/center/`: Unified settings engine featuring dynamic, live Connected Services health cards (Company Profile, Tax Slabs, Printer Engine, WhatsApp) instead of hardcoded pending values.
2. **Enterprise Dashboard Hub (`/enterprise/enterprise-dashboard-hub`, `/api/enterprise/dashboard/`):**
   - Built with `.ds-page`, `.ds-card`, `.ds-toolbar`, and `.ds-metric-grid` for active pipelines, deals, pipeline valuation, and enterprise customer portfolios.
   - Strict company/tenant scoping enforced for non-superusers. Staff member access gated.
   - `/api/enterprise/dashboard/` verified with 100% JSON schema backward compatibility (`version`, `platform`, `workspace`, `modules`, `permissions`).
3. **Company Team & Support Workspace (`/accounts/team-support/`):**
   - Standardized to CRM design system with empty-state security messaging when identity mapping is ungated.
   - Tenant-scoped staff directory, worker-type and lifecycle filters, and internal real-time team messaging channels.
4. **Team & Support Identity Mapping (`/settings/team-support-mapping/`):**
   - Superadmin-only explicit bridge between CRM companies and Platform Identity tenants/branches.
   - Controlled approval protocol: strictly requires `confirmation="MAP"`; rejects non-superusers with `PermissionDenied`.
5. **Billing Plan Management (`/billing/plan-management/`):**
   - Authoritative source-of-truth: dynamically checks active `BillingSubscription` and falls back to `get_effective_plan(request.user)`.
   - Feature comparison grid and direct upgrade action buttons styled to CRM cards.

---"""

assert target in c, "Target not found in BILLENTRA_COMPLETE_UI_INVENTORY.md"
c2 = c.replace(target, replacement, 1)

with open(p, 'w', encoding='utf-8') as f:
    f.write(c2)

print("SUCCESS: Updated BILLENTRA_COMPLETE_UI_INVENTORY.md with Step 24")

