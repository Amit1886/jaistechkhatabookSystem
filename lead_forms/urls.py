from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    LeadFormViewSet,
    LeadFormFieldViewSet,
    LeadFormSubmissionViewSet,
    public_form_view,
)

router = DefaultRouter()
router.register("forms",       LeadFormViewSet,           basename="lead-forms")
router.register("form-fields", LeadFormFieldViewSet,      basename="lead-form-fields")
router.register("submissions", LeadFormSubmissionViewSet, basename="lead-form-submissions")

urlpatterns = [
    path("api/",          include(router.urls)),
    # Public facing form (no auth)
    path("forms/<uuid:form_key>/", public_form_view, name="lead-form-public"),
]
