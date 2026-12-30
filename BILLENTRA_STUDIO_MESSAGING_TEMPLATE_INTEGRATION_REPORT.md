# Studio / Video / Messaging Integration Audit

## Reusable systems discovered

- Content Studio: `DesignTemplate`, media/gallery migrations, template API/viewset, owner-aware template visibility.
- Video Studio: `VideoStudioTemplate`, `VideoStudioAsset`, project/version/render-job models, existing media storage and rendering services.
- WhatsApp: existing official/provider architecture, `BotTemplate`, `BroadcastCampaign`, provider adapters, campaign reporting and task path.
- SMS: shared global local templates, SMS-specific provider/credit/log architecture.
- RCS: tenant-scoped draft/consent/message/provider/usage foundation and rich payload validator.

## Actual integration implemented

None in this batch. A Studio-to-message selection bridge does not yet exist. Creating a generic media copy, duplicate template editor, or shared campaign model now would violate the reuse and separation requirements.

## Safe bridge design

Use references—not copied files—to Content Studio/Video Studio asset IDs. Add channel-specific conversion services:

- SMS: extract text/variables and calculate segments; never attach media.
- RCS: validate text/cards/carousels/actions against provider capability and HTTPS media.
- WhatsApp: use only the existing official/BSP adapter/template approval data.

Each channel must store its own provider readiness, approval and usage record. Studio internal approval cannot imply provider approval.

Status: **CONDITIONAL**. Reuse map complete; no unsafe duplicate implementation or live provider action was introduced.
