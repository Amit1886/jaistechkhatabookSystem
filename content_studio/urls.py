from django.urls import path
from . import views

app_name = "content_studio"

urlpatterns = [
    path("dashboard", views.DashboardView.as_view(), name="dashboard"),
    path("designs/", views.DesignProjectListView.as_view(), name="design_list"),
    path("designs/create/", views.DesignProjectCreateView.as_view(), name="design_create"),
    path("designs/create/from-product/<int:pk>/", views.DesignProjectCreateFromProductView.as_view(), name="design_create_from_product"),
    path("designs/<int:pk>/", views.DesignProjectDetailView.as_view(), name="design_detail"),
    path("designs/<int:pk>/edit/", views.DesignProjectEditView.as_view(), name="design_edit"),
    path("designs/<int:pk>/duplicate/", views.DesignProjectDuplicateView.as_view(), name="design_duplicate"),
    path("designs/<int:pk>/delete/", views.DesignProjectDeleteView.as_view(), name="design_delete"),
    path("designs/<int:pk>/resize/", views.DesignProjectResizeView.as_view(), name="design_resize"),
    path("designs/<int:pk>/publish/", views.DesignProjectPublishView.as_view(), name="design_publish"),
    path("designs/<int:pk>/export/", views.DesignProjectExportView.as_view(), name="design_export"),
    path("designs/<int:pk>/export/png/", views.DesignProjectPngExportView.as_view(), name="design_export_png"),
    path("designs/<int:pk>/export/<str:export_format>/", views.DesignProjectPngExportView.as_view(), name="design_export_image"),
    path("designs/<int:pk>/versions/", views.design_versions_list_view, name="design_versions_list"),
    path("designs/<int:pk>/versions/<int:version_id>/restore/", views.DesignProjectRestoreVersionView.as_view(), name="design_restore_version"),
    path("templates/", views.DesignTemplateListView.as_view(), name="template_list"),
    path("templates/create/", views.DesignTemplateCreateView.as_view(), name="template_create"),
    path("templates/<int:pk>/", views.DesignTemplateDetailView.as_view(), name="template_detail"),
    path("templates/<int:pk>/use/", views.DesignTemplateUseView.as_view(), name="template_use"),
    path("templates/<int:pk>/favorite/", views.DesignTemplateFavoriteView.as_view(), name="template_favorite"),
    path("templates/<int:pk>/delete/", views.DesignTemplateDeleteView.as_view(), name="template_delete"),
    path("brands/", views.BrandKitListView.as_view(), name="brand_list"),
    path("brands/create/", views.BrandKitCreateView.as_view(), name="brand_create"),
    path("brands/<int:pk>/", views.BrandKitDetailView.as_view(), name="brand_detail"),
    path("qr/", views.StudioQrCodeView.as_view(), name="qr_code"),
    path("media/", views.StudioMediaLibraryView.as_view(), name="media_list"),
    path("media/upload/", views.StudioMediaUploadView.as_view(), name="media_upload"),
    path("media/<int:pk>/delete/", views.StudioMediaDeleteView.as_view(), name="media_delete"),
    path("editor/", views.LegacyStudioEditorRedirectView.as_view(), name="legacy_editor"),
    path("editor/advanced/", views.LegacyStudioEditorRedirectView.as_view(), name="legacy_advanced_editor"),
    path("editor/<int:pk>/", views.LegacyStudioProjectEditorRedirectView.as_view(), name="legacy_project_editor"),
    path("designs/<int:pk>/editor/", views.DesignEditorView.as_view(), name="design_editor"),
    path("designs/<int:pk>/assign-channel/", views.assign_channel_screen_view, name="assign_channel_screen"),
    path("designs/<int:pk>/advanced-editor/", views.DesignAdvancedEditorView.as_view(), name="design_advanced_editor"),
    path("themes/", views.ThemesView.as_view(), name="themes"),
    path("designs/<int:pk>/social/publish/", views.SocialPublishView.as_view(), name="social_publish"),
    path("designs/<int:pk>/ai/suggestions/", views.StudioAISuggestionsView.as_view(), name="ai_suggestions"),
    path("spa/", views.StudioSPAView.as_view(), name="spa"),
    # Phase 19 — Marketing Intelligence Dashboard
    path("intelligence/", views.MarketingIntelligenceView.as_view(), name="intelligence_dashboard"),
    # Phase 16 — Bulk Creative Factory
    path("bulk-factory/", views.BulkCreativeFactoryView.as_view(), name="bulk_factory"),
    path("bulk-factory/generate/", views.BulkCreativeGenerateView.as_view(), name="bulk_generate"),
    # Phase J18-C3 — Unified Document & Channel Assignment
    path("unified-assignment/status/", views.unified_assignment_status_view, name="unified_assignment_status"),
    path("unified-assignment/mutate/", views.unified_assignment_mutate_view, name="unified_assignment_mutate"),
]
