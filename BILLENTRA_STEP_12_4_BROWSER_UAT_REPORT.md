# BILLENTRA STEP 12.4 — BROWSER UAT REPORT

**Status:** **BLOCKED** (Sandboxed environment cannot reach host `http://127.0.0.1:8080/`)

## Manual Verification Steps (Host Browser at `http://127.0.0.1:8080/`)
1. Log in as an authenticated, subscribed user and open `http://127.0.0.1:8080/settings/document-templates/`.
2. Confirm the invoice preview iframe (`?preview=1&document_type=invoice`) renders without `VariableDoesNotExist` and displays `PREVIEW-2026-001` and the current local date.
3. Open an existing saved invoice print/PDF view and confirm its original transaction date is retained.
4. Select a template, click **Save Changes**, reload the page, and confirm the selection persists.
5. Verify a second user retains independent template selections, and an unsubscribed user redirects to `/billing/upgrade/`.
6. Confirm browser DevTools console has no unhandled errors.
