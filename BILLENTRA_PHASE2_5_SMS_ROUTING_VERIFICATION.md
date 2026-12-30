# Phase 2.5 — SMS Routing Verification

## Verified route resolution

| Named route | Reversed path | Resolved view name |
|---|---|---|
| `sms_center:provider_list` | `/settings/sms/providers/` | `sms_center:provider_list` |
| `sms_center:template_list` | `/settings/sms/templates/` | `sms_center:template_list` |
| `rcs_messaging:hub` | `/messaging/rcs/` | `rcs_messaging:hub` |

The Django URL reverse/resolve command exited 0. The SMS dashboard template uses the first two named routes and contains no former `/superadmin/sms_center/smsprovidersettings/` or `/superadmin/sms_center/smstemplate/` action link.

## Server-side policy inspection

- All new views have `login_required`.
- Non-superusers are redirected from write POSTs server-side; this is not only a hidden-button policy.
- Superusers use the same Billentra pages, not Django Admin, for global configuration/template writes.
- Provider list context does not contain `api_key`; the key is rendered only as a Boolean configuration status. The edit input is password-style and blank edits retain the existing value.
- The model schema is global (no tenant FK): normal users receive provider safe-status and enabled shared templates only. This is the intended conservative policy; it is not tenant-owned configuration.
- Back navigation is named-route based and returns to `/settings/sms/`.

## Tests and limitation

The added Django client tests cover routes, lack of admin links, safe provider rendering, server-side write denial, enabled-template filtering, and superuser template creation. Their isolated execution has no final result yet; see the bootstrap diagnostic. Template compilation and source compilation passed.

Browser result: **NOT TESTED**. No browser/server was started.

Status: **CONDITIONAL** — code and route evidence pass; client-test completion and authenticated browser evidence are pending.
