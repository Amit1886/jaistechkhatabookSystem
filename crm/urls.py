from django.urls import include, path
from rest_framework.routers import DefaultRouter

from crm.views import (
    CallLogViewSet,
    CRMDashboardView,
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
)

app_name = "crm"

router = DefaultRouter()
router.register("customers", CustomerProfileViewSet, basename="crm-customers")
router.register("notes", CustomerNoteViewSet, basename="crm-notes")
router.register("calls", CallLogViewSet, basename="crm-calls")
router.register("followups", FollowUpViewSet, basename="crm-followups")
router.register("pipelines", PipelineViewSet, basename="crm-pipelines")
router.register("pipeline-stages", PipelineStageViewSet, basename="crm-pipeline-stages")
router.register("deals", DealViewSet, basename="crm-deals")

urlpatterns = [
    path("dashboard/", CRMDashboardView.as_view(), name="dashboard"),
    path("leads/", LeadsUnifiedView.as_view(), name="leads_unified"),
    path("customers/", CustomersListView.as_view(), name="customers_list"),
    path("customer/<int:pk>/", CustomerDetailView.as_view(), name="customer_detail"),
    path("customer/<int:pk>/360/", CRM360View.as_view(), name="customer_360"),
    path("deals/", DealListView.as_view(), name="deals_list"),
    path("deals/kanban/", DealKanbanView.as_view(), name="deals_kanban"),
    path("pipelines/", PipelineListView.as_view(), name="pipeline_list"),
    path("pipelines/<int:pk>/", PipelineDetailView.as_view(), name="pipeline_detail"),
    path("notes/", NotesListView.as_view(), name="notes_list"),
    path("calls/", CallsListView.as_view(), name="calls_list"),
    path("followups/", FollowUpsListView.as_view(), name="followups_list"),
    path("api/", include(router.urls)),
]
