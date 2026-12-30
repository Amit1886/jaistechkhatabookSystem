# BILLENTRA STEP 12.3 — BROWSER VERIFICATION REPORT
- Live browser verification against `http://127.0.0.1:8080/` was **BLOCKED** in the sandboxed shell (no host network/port access).
- Manual verification steps for normal Windows PowerShell / browser: open `http://127.0.0.1:8080/settings/document-templates/` as an entitled user, verify `?preview=1&document_type=invoice` renders with date and document number, and confirm Save Changes persists across reload.
