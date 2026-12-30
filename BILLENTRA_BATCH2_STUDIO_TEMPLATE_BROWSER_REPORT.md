# Batch 2 — Studio Template Browser

## Implemented

The existing RCS Messaging Hub now has **Browse Studio Templates**. It opens an in-page modal and calls the new authenticated route:

`/messaging/rcs/studio-library/` (`rcs_messaging:studio_library`)

The browser searches existing records only:

- Content Studio `DesignTemplate` records visible to the resolved business owner or public templates.
- Owner-scoped `StudioMediaAsset` records.
- Completed `VideoRenderJob` records only; queued/rendering/failed outputs are excluded.

It supports text search, content type filter, SMS/RCS/WhatsApp local-preview channel selection, reference IDs, category/type, creator/updated metadata, and compatibility details. It does not create a template library, copy an asset, write a campaign, or call a provider.

## Security controls

The endpoint is `login_required`, resolves the active RCS tenant, calls existing `ensure_tenant_access`, resolves the business owner, and applies owner/public filters server-side. It returns storage URLs only as existing media URL references, never a filesystem path or credential.

## Evidence

- URL reverse/resolve: `/messaging/rcs/studio-library/` → `rcs_messaging:studio_library`.
- RCS hub template compilation: pass.
- Browser and database-backed ownership integration tests: not run due active DB/test bootstrap restrictions.

Status: **CONDITIONAL**.
