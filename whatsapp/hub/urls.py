"""
whatsapp.hub.urls
=================
URL patterns for the Hub Management API.
Included under: api/v1/whatsapp/hub/
"""
from django.urls import path

from whatsapp.hub import views

urlpatterns = [
    # Provider registry
    path("providers/",                              views.hub_providers_list,       name="hub-providers-list"),

    # Account configuration list (tenant-scoped)
    path("configs/",                               views.hub_configs_list,          name="hub-configs-list"),

    # Per-account operations
    path("configs/<uuid:account_id>/status/",      views.hub_config_status,         name="hub-config-status"),
    path("configs/<uuid:account_id>/capabilities/",views.hub_config_capabilities,   name="hub-config-capabilities"),
    path("configs/<uuid:account_id>/test/",        views.hub_config_test,           name="hub-config-test"),
    path("configs/<uuid:account_id>/healthcheck/", views.hub_config_healthcheck,    name="hub-config-healthcheck"),
    path("configs/<uuid:account_id>/activate/",    views.hub_config_activate,       name="hub-config-activate"),
    path("configs/<uuid:account_id>/pause/",       views.hub_config_pause,          name="hub-config-pause"),
    path("configs/<uuid:account_id>/deactivate/",  views.hub_config_deactivate,     name="hub-config-deactivate"),

    # Audit trail
    path("audit/",                                 views.hub_audit_log,             name="hub-audit-log"),
]
