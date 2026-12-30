from django.urls import path
from . import views
from . import company_views
from . import locale_api_views
from . import translation_views
from system_mode import views as system_mode_views

app_name = "core_settings"

urlpatterns = [
    path("", views.settings_dashboard, name="dashboard"),
    path("team-support-mapping/", views.team_support_mapping, name="team_support_mapping"),
    path("center/", views.settings_center, name="settings_center"),
    path("system-mode/", system_mode_views.system_mode_panel, name="system_mode_panel"),
    path("permissions/", views.user_permissions_view, name="user_permissions"),
    path("plans/", views.plan_permissions_view, name="plan_permissions"),
    path("user-overrides/", views.user_feature_overrides_view, name="user_feature_overrides"),
    path("api/settings/all/", views.api_settings_all, name="api_settings_all"),
    path("api/settings/update/", views.api_settings_update, name="api_settings_update"),

    # Step 13D-2 Centralized Multilingual Language Engine API
    path("api/locale/config/", locale_api_views.api_language_config_view, name="api_locale_config"),
    path("api/locale/preference/", locale_api_views.api_set_language_preference_view, name="api_locale_preference"),
    path("api/locale/catalogs/health/", locale_api_views.api_catalog_health_view, name="api_locale_catalog_health"),

    # Step 13D-4 Regional Formatting API
    path("api/locale/regional-profile/", locale_api_views.api_regional_profile_view, name="api_locale_regional_profile"),
    path("api/locale/format/", locale_api_views.api_regional_format_view, name="api_locale_regional_format"),

    # Step 13D-3 Universal Translation Factory
    path("translations/", translation_views.translation_dashboard_view, name="translation_dashboard"),
    path("api/translations/list/", translation_views.api_translation_list_view, name="api_translation_list"),
    path("api/translations/approve/", translation_views.api_translation_approve_view, name="api_translation_approve"),
    path("api/translations/reject/", translation_views.api_translation_reject_view, name="api_translation_reject"),
    path("api/translations/compile/", translation_views.api_translation_compile_view, name="api_translation_compile"),

    # Step 13D-6 Global Language Readiness & Controlled Activation
    path("language-readiness/", views.language_readiness_dashboard_view, name="language_readiness_dashboard"),
    path("api/qa/audit/", views.api_language_qa_audit_view, name="api_language_qa_audit"),

    # Company Management Center Hierarchy
    path("company/", company_views.company_overview_view, name="company_overview"),
    path("company/overview/", company_views.company_overview_view, name="company_overview_alias"),
    path("company/profile/", company_views.company_profile_view, name="company_profile"),
    path("company/create/", company_views.company_create_view, name="company_create"),
    path("company/branches/", company_views.company_branches_view, name="company_branches"),
    path("experience-mode/", company_views.experience_mode_switch_view, name="experience_mode_switch"),
    path("company/users/", company_views.company_users_view, name="company_users"),
    path("company/roles/", company_views.company_roles_view, name="company_roles"),
    path("company/reports/", company_views.company_reports_view, name="company_reports"),
    path("company/subscriptions/", company_views.company_subscriptions_view, name="company_subscriptions"),
    path("company/backup/", views.company_backup_view, name="company_backup"),
    path("company/backup/export/", views.company_backup_export, name="company_backup_export"),
    path("company/backup/restore/", views.company_backup_restore, name="company_backup_restore"),
]
