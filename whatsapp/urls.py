from django.urls import path

from whatsapp import campaign_views, control_views, setup_views, views, visual_views, hub_views

app_name = "whatsapp"

urlpatterns = [
    path("", control_views.whatsapp_control_center, name="control_center"),

    # ── WhatsApp Hub Integration Dashboard (Phase 4) ──────────────────────────
    path("hub/", hub_views.whatsapp_hub_dashboard, name="hub_dashboard"),

    # Modern dashboard (simplified UI)
    path("dashboard/", views.whatsapp_accounting_dashboard, name="dashboard"),
    path("accounting/", views.whatsapp_accounting_dashboard, name="accounting_dashboard"),
    path("setup/", setup_views.whatsapp_setup_wizard, name="setup_wizard"),
    path("setup/poll/", setup_views.whatsapp_setup_poll, name="setup_poll"),
    path("mini/<uuid:account_id>/", control_views.whatsapp_mini_site, name="mini_site"),

    # User-side visual drag & drop bot builder (per WhatsApp account)
    path("accounts/<uuid:account_id>/visual-flows/", visual_views.visual_flow_list, name="visual_flow_list"),
    path(
        "accounts/<uuid:account_id>/visual-flows/<uuid:flow_id>/builder/",
        visual_views.visual_flow_builder,
        name="visual_flow_builder",
    ),
    # Phase 6: Campaign Reports & Preview
    path("campaigns/reports/", campaign_views.campaign_reports_view, name="campaign_reports"),
    path("campaigns/<uuid:campaign_id>/preview/", campaign_views.campaign_preview_api, name="campaign_preview_api"),
    path("campaigns/<uuid:campaign_id>/report/", campaign_views.campaign_detail_report, name="campaign_detail_report"),
    path("webhook/meta/", views.meta_whatsapp_webhook, name="meta_whatsapp_webhook"),
    path("delivery-status/<str:doc_type>/<int:doc_id>/", views.whatsapp_document_delivery_status, name="document_delivery_status"),
    path("share-pdf/<str:doc_type>/<int:doc_id>/", views.whatsapp_share_document_pdf, name="share_document_pdf"),
]

