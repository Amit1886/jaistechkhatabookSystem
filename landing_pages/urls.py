from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    LandingPageViewSet,
    LandingPageSectionViewSet,
    LandingPageSubmissionViewSet,
    public_landing_page_view,
)

router = DefaultRouter()
router.register("pages",       LandingPageViewSet,           basename="landing-pages")
router.register("sections",    LandingPageSectionViewSet,    basename="landing-page-sections")
router.register("submissions", LandingPageSubmissionViewSet, basename="landing-page-submissions")

urlpatterns = [
    path("api/",       include(router.urls)),
    # Public landing page (SEO-friendly slug URL)
    path("lp/<slug:slug>/", public_landing_page_view, name="landing-page-public"),
]
