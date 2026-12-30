# Batch 2 — Channel Compatibility Service

## New reusable local-only service

`rcs_messaging.content_library.convert_for_channel()` converts a Studio reference into a structured local draft result:

- `compatible`
- `compatible_with_modifications`
- `unsupported`
- `provider_approval_required`

It surfaces explanatory reasons rather than silently dropping unsupported media/content.

| Channel | Implemented local preview |
|---|---|
| SMS | Text, `{{variables}}`, character count, segment estimate, basic GSM-7/Unicode indicator; media warning |
| RCS | Existing rich payload validation, card/carousel/media/action validation and provider-capability warning |
| WhatsApp | Header/body/footer/buttons/media reference shape and explicit provider-approval-required state |

## Contract evidence

A no-database Python contract test passed for SMS with media warning, an RCS carousel, and WhatsApp provider approval requirement. Source compilation passed.

No configured-provider capability query, provider approval, real recipient, send, credit debit, wallet debit, or external call occurs.

Status: **CONDITIONAL**. Actual adapter capability data and provider approval integration remain pending.
