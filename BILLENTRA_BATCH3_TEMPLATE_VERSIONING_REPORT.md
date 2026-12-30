# Batch 3 — Template Versioning Report

## Reuse matrix

| Existing component | Reused for | Limitation |
|---|---|---|
| Content Studio `DesignVersion` | Design project snapshots | No channel, tenant, provider or review state |
| Video Studio versions/renders | Original project/render references | No messaging governance fields |
| Content Studio `ContentApproval` | Social `ContentPost` approval precedent | Limited to social posts |
| WhatsApp `BotTemplate` | Provider/channel content source | No internal revision/reviewer history |
| RCS message/provider models | Tenant/consent/provider boundaries | No reusable template approval lifecycle |

## Implemented additive foundation

Added `MessagingTemplateVersion` in the existing `rcs_messaging` app. It is reference-only and stores source system/reference, channel, language, immutable content snapshot, variable schema, media references, brand reference, change summary, internal status, independent provider status/reference, creator and approval metadata.

Version numbers are unique per tenant/source/channel. `create_version()` uses a transaction lock and increments the version number. Approved snapshots cannot be mutated via model save; edits must create a later version.

Migration: `rcs_messaging/migrations/0002_messaging_governance.py`. It is additive and **not applied** to the active database.

Status: **CONDITIONAL** — model/service foundation implemented; active DB migration, browser workflow and isolated DB test evidence pending.
