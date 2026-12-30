from django.urls import path

from .ui_views import admin_document_templates, document_templates_settings, print_settings_view, template_designer_view

urlpatterns = [
    path("settings/document-templates/", document_templates_settings, name="document_templates_settings"),
    path("settings/document-templates/designer/", template_designer_view, name="template_designer_view"),
    path("admin/document-templates/", admin_document_templates, name="admin_document_templates"),
    path("settings/print-settings/", print_settings_view, name="print_settings_view"),
]
