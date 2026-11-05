from django.urls import include, path
from rest_framework.routers import DefaultRouter

from crm.views import (
    CallLogViewSet,
    CRMDashboardView,
    CRMInteractionViewSet,
    CallsListView,
    CustomerDetailView,
    CRM360View,
    CustomersListView,
    CustomerNoteViewSet,
    CustomerProfileViewSet,
    DealKanbanView,
    DealListView,
    DealViewSet,
    FollowUpViewSet,
    FollowUpsListView,
    PipelineDetailView,
    PipelineListView,
    PipelineViewSet,
    PipelineStageViewSet,
    NotesListView,
    LeadsUnifiedView,
    LeadCreateView,
    LeadDashboardActionView,
    LeadBulkImportView,
    NoteCreateView,
    CallCreateView,
    FollowUpCreateView,
    FollowUpCompleteView,
    MeetingActionView,
)
from crm.customer_forms import CustomerCreateView, CustomerUpdateView

app_name = "crm"

router = DefaultRouter()
router.register("customers", CustomerProfileViewSet, basename="crm-customers")
router.register("notes", CustomerNoteViewSet, basename="crm-notes")
router.register("calls", CallLogViewSet, basename="crm-calls")
router.register("followups", FollowUpViewSet, basename="crm-followups")
router.register("pipelines", PipelineViewSet, basename="crm-pipelines")
router.register("pipeline-stages", PipelineStageViewSet, basename="crm-pipeline-stages")
router.register("deals", DealViewSet, basename="crm-deals")
router.register("interactions", CRMInteractionViewSet, basename="crm-interactions")

urlpatterns = [
    # ── Main pages ──────────────────────────────────────────────────────────
    path("dashboard/", CRMDashboardView.as_view(), name="dashboard"),
    path("leads/", LeadsUnifiedView.as_view(), name="leads_unified"),
    path("leads/new/", LeadCreateView.as_view(), name="lead_create"),
    path("leads/import/", LeadBulkImportView.as_view(), name="lead_bulk_import"),
    path("leads/<int:pk>/action/", LeadDashboardActionView.as_view(), name="lead_dashboard_action"),
    path("customers/", CustomersListView.as_view(), name="customers_list"),
    path("customers/new/", CustomerCreateView.as_view(), name="customer_create"),
    path("customers/create/", CustomerCreateView.as_view(), name="customer_create_alias"),
    path("customer/<int:pk>/edit/", CustomerUpdateView.as_view(), name="customer_edit"),
    path("customer/<int:pk>/", CustomerDetailView.as_view(), name="customer_detail"),
    path("customer/<int:pk>/360/", CRM360View.as_view(), name="customer_360"),
    path("deals/", DealListView.as_view(), name="deals_list"),
    path("deals/kanban/", DealKanbanView.as_view(), name="deals_kanban"),
    path("pipelines/", PipelineListView.as_view(), name="pipeline_list"),
    path("pipelines/<int:pk>/", PipelineDetailView.as_view(), name="pipeline_detail"),
    path("notes/", NotesListView.as_view(), name="notes_list"),
    path("calls/", CallsListView.as_view(), name="calls_list"),
    path("followups/", FollowUpsListView.as_view(), name="followups_list"),

    # ── HTML form handlers (called by modal forms) ────────────────────────
    path("notes/create/", NoteCreateView.as_view(), name="note_create"),
    path("calls/create/", CallCreateView.as_view(), name="call_create"),
    path("followups/create/", FollowUpCreateView.as_view(), name="followup_create"),
    path("followups/<int:pk>/complete/", FollowUpCompleteView.as_view(), name="followup_complete"),
    path("meetings/launch/", MeetingActionView.as_view(), name="meeting_action"),

    # ── REST API ─────────────────────────────────────────────────────────
    path("api/", include(router.urls)),
]
