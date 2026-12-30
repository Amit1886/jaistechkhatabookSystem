# Batch 2 — Video Asset Integration

## Reuse-first implementation

The same Studio browser lists only existing completed Video Studio render jobs owned by the resolved business owner. Each item keeps a `video_studio:render:<id>` reference and points to its existing output/thumbnail storage reference. No download/re-upload or copied media row occurs.

Unfinished, degraded, failed, queued, preparing, rendering, encoding, and uploading jobs are not treated as ready messaging assets. The browser does not state that any asset is WhatsApp/RCS-provider approved.

## Compatibility behavior

- SMS shows a modification warning: media cannot be attached; approved text/link content is needed.
- RCS validates local payload shape and HTTPS media requirements; provider capability, consent, brand/agent launch remain unverified gates.
- WhatsApp returns local content with `provider_approval_required`; it does not claim official template approval.

Status: **CONDITIONAL** — static contract verified, authenticated browser and tenant asset tests pending.
