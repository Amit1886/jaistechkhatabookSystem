# SMS Provider/Templates User-Facing UI Fix

## Root cause

`sms_center/templates/sms_center/dashboard.html` hard-coded Django Admin paths: `/superadmin/sms_center/smsprovidersettings/` and `/superadmin/sms_center/smstemplate/`. No user-facing provider/template URLs existed in `sms_center/urls.py`. This was a template routing defect, not an authentication fallback.

## Implemented

- New Billentra routes: `/settings/sms/providers/` (`sms_center:provider_list`) and `/settings/sms/templates/` (`sms_center:template_list`), with edit routes below each.
- Dashboard actions now resolve via named user-facing URLs; no normal dashboard action links to `/superadmin/`.
- Provider page lists safe status only: provider/channel, configured/disabled state, and explicitly unverified health. API keys are never rendered.
- Template page has search/category filtering and shows enabled shared templates to non-admin users.
- Global messaging administrators receive same-app create/edit forms. API key input is password-style and blank edits retain the stored value.
- Global model limitation: `SMSProviderSettings` and `SMSTemplate` lack tenant foreign keys. Tenant users therefore cannot mutate them; they receive safe read-only status/only enabled template visibility. No unsafe pseudo tenant isolation was introduced.

## Files changed

`sms_center/forms.py`, `views.py`, `urls.py`, `tests.py`, dashboard template, and four new user-facing templates. No migrations were added or applied.

## Verification

- Python compilation: pass.
- Django template compilation for all changed SMS/RCS templates: pass.
- Focused isolated test command was started with a unique disposable DB run ID. It reached migration bootstrap but no final test output was available; the spawned test Python processes remain active and were not terminated. Result: **BLOCKED / no final result**.
- No browser/server test was run because the active database has an unidentified external writer.

Status: **CONDITIONAL**. The redirect defect is fixed by named user-facing routes; browser and final isolated-test evidence remain required.
