# PHASE 14B-1.5: NON-DRF API SECURITY AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.5 — Security Evidence Verification  
**Mode:** Strict Read-Only Audit  

---

## 1. Executive Summary

This report assesses the 130 non-DRF endpoints mounted under `/api/` prefixes that operate outside Django REST Framework's `REST_FRAMEWORK` settings pipeline.

---

## 2. Categorization & Security Assessment

### Category 1: Webhook Handlers (Django `View` classes)
- **Endpoints:**
  - `api/leads/webhook/` (`crm_webhooks.views.LeadWebhookView`)
  - `api/leads/webhook/facebook/` (`crm_webhooks.views.FacebookLeadWebhookView`)
  - `api/leads/webhook/google/` (`crm_webhooks.views.GoogleLeadWebhookView`)
  - `api/whatsapp/webhook/` (`whatsapp.views.whatsapp_unified_webhook`)
  - `api/whatsapp/meta/<uuid:account_id>/webhook/` (`whatsapp.webhooks.whatsapp_meta_webhook`)
  - `api/whatsapp/gateway/<uuid:account_id>/inbound/` (`whatsapp.webhooks.whatsapp_gateway_inbound_webhook`)
- **Security Mechanism:**
  - HMAC SHA256 signature verification (`X-Lead-Signature`, `X-Hub-Signature-256`) using pre-shared secrets (`LEAD_WEBHOOK_SECRET`, `WHATSAPP_APP_SECRET`).
  - Constant-time string comparison (`django.utils.crypto.constant_time_compare`) to prevent timing attacks.
  - Body payload size capping (maximum 256 KB) to prevent memory exhaustion attacks.
  - Inbound rate limiting via Django cache (120 req/min per company).
- **Status:** **Secured & Production Ready**.

### Category 2: Internal Micro-Endpoints & AI Tools (Function-Based Views)
- **Endpoints:**
  - `api/ai/reorder-plan/` (`commerce.views.api_ai_reorder_plan`)
  - `api/dashboard/reorder-summary/` (`commerce.views.api_dashboard_reorder_summary`)
  - `api/voice/command/` (`voice.views.api_voice_command`)
- **Security Mechanism:**
  - Protected by `@login_required` and `@require_GET` / `@require_POST`.
  - Feature-gating verification (`ai_tools_enabled`, `voice_enabled`).
- **Status:** **Secured & Production Ready**.

### Category 3: Legacy Polling & Live Feed Endpoints
- **Endpoints:**
  - `api/orders/live-feed/` (`commerce.views.api_orders_live_feed`)
  - `api/whatsapp/order-inbox/` (`commerce.views.api_whatsapp_order_inbox`)
- **Audit Finding & Gap Identification:**
  - **[GAP-01] Missing Authentication on `api_orders_live_feed`:**
    ```python
    @require_GET
    def api_orders_live_feed(request):
        owner_id = request.GET.get("owner_id")
        owner = None
        if request.user.is_authenticated:
            owner = request.user
        if not owner and owner_id:
            owner = User.objects.filter(id=owner_id).first()
    ```
    - **Observed Behavior:** An anonymous caller passing `?owner_id=1` receives the live WhatsApp orders and customer phone numbers for user 1 with HTTP 200 OK!
    - **Classification:** **P1 — High Severity**
    - **Remediation Requirement:** Add `@login_required` or token authentication to ensure anonymous callers cannot query arbitrary `owner_id` feeds. Documented for remediation in Phase 14B-2.

