# STEP 11A — FRONTEND & API COMPATIBILITY REPORT

**Project:** JaisTech ERP / Billentra  
**Phase:** 11A — Tenant Security, Permission Alignment & Inspection API Foundation  
**Frontend Modification Scope:** STRICT ZERO CHANGES (All templates, CSS, base shell, navigation, modals, drawers, and `static/js/*` preserved intact for Phase 11C/11D)

---

## 1. Compatibility Contract With Existing Frontend Callers

| Existing Frontend Caller | Backend Endpoint Consumed | Phase 11A Security Change | Frontend Caller Compatibility Impact |
|---|---|---|---|
| `static/js/universal_clickable_content.js` (`openSourceExplanation`, lines 220–242) | `GET /api/transactions/<ref_type>/<ref_id>/source-explanation/` (`clickable_service.py`) | Enforced `_REF_TYPE_PERMS` RBAC/APGS/ABAC checks (`403`), resolved `resolve_business_owner` across sub-users/`TenantMembership`, enforced owner checks on related objects, normalized `404` error message. | **100% Backward Compatible:** On `200`, JSON shape (`status: "success"`, `identity`, `entities`, `payment_source`, `voucher`, `journal_entries`, `financial_summary`, `reconciliation`, `provenance_state`, `source_headline`, `full_360_url`) is identical. On `403`/`404`, `universal_clickable_content.js` line 222 reads `errData.message` and renders its controlled warning card cleanly without crash. |
| `static/js/omni_search_modal.js` (`Ctrl+K` Search) | `GET /api/v1/search/` (`core/views_omni_search.py` -> `OmniSearchService.search`) | Replaced raw `owner=user` with `resolve_business_owner`, fixed `Product` query (`Q(owner=owner) \| Q(owner__isnull=True, category__owner=owner)`), gated each search group (`parties`, `products`, `documents`, `payments`, `accounting`) with APGS/ABAC view checks. | **100% Backward Compatible:** Preserves `{query, total_results, groups}` JSON schema; sub-users now receive authorized tenant results instead of empty lists, while unauthorized groups are cleanly excluded server-side. |
| Document Graph Consumers (`core/views_identity.py`) | `GET /api/v1/identity/relationships/?type=<t>&id=<id>` (`CentralIdentityService.get_document_source_relationships`) | Fixed unscoped P0 IDOR; now enforces APGS/ABAC check (`403`), valid positive int (`400`), `resolve_business_owner` scoping, and owner checks on `successors` / `payments` / `party` (`404` on mismatch). | **100% Backward Compatible for authorized callers:** JSON `{status: "success", doc_type, doc_id, relationships}` preserved identically; unauthorized cross-tenant probing now fails closed (`403`/`404`). |
| Portal Templates (`portal/templates/portal/*.html`) | Existing routes preserved; added `GET /portal/api/inspect/<mode>/<entity_type>/<entity_id>/` | Additive endpoint under `@portal_login_required(api=True)` scoped strictly to `(portal_user.owner, portal_user.party)` and role allowlist. | **Zero breaking change:** Existing portal UI pages unmodified; future Phase 11C/11D portal quick-view can bind directly without cross-tenant or internal-field risk. |
| AR-CSSPS Draft API Consumers | `GET /api/purchase-automation/drafts/<pk>/` & `/process/`, `/approve/` (`automation_api_views.py`) | Replaced broken `permissions.PermissionDenied` (500 bug) with `DRFPermissionDenied` (`403`) and aligned tenant resolution to `get_owner_from_request`. | **Fixed Crash / Preserved Contract:** Authorized sub-users now get `200`; unauthorized cross-tenant callers get controlled HTTP `403` instead of HTTP `500`. |

---

## 2. Phase 11A API Contract Delivered for Phase 11C/11D Frontend Rollout

All three JSON endpoints required by `BILLENTRA_GLOBAL_CLICKABLE_RECORDS_HISTORY_POPUP_UX_SPEC.md` are now ready and verified server-side without yet exposing UI popup JS:

1. `GET /api/inspect/preview/<entity_type>/<entity_id>/` — Returns compact preview (`display_code`, `title`, `hindi_summary`, `status_badge`, `fields`) for hover/tap popovers.
2. `GET /api/inspect/history/<entity_type>/<entity_id>/?page=1` — Returns paginated timeline (`timeline[]`, `pagination: {page, has_more, page_size}`) for `#billentraHistoryDrawer` (Left Panel).
3. `GET /api/inspect/detail/<entity_type>/<entity_id>/` — Returns full card (`fields`, `line_items`, `related_refs`, `actors`, `audit_events`, and role-gated `advanced_details` for admins only) for `#billentraDetailModal` (Center Modal + Back Stack).

---

## 3. Verification of Untouched Global Shell & Static Assets

Checked via `git diff --stat` and file inspection:
- `templates/core/base_ui.html`: Unmodified.
- `static/js/universal_clickable_content.js`: Unmodified.
- `accounts/templates/accounts/dashboard.html`: Unmodified.
- `core/templatetags/enterprise_navigation.py`: Unmodified by Phase 11A (pre-existing user edits preserved).
- Bootstrap 5.3.3, `confirm_modal.js`, `omni_search_modal.js`, and `universal_realtime_erp.js`: Unmodified.
