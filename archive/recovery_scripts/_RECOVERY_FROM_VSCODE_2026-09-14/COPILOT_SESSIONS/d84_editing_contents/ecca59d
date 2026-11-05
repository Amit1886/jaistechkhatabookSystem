from django.urls import path

from .views import ExtractAPIView, SearchAPIView

urlpatterns = [
    path("search/", SearchAPIView.as_view(), name="web-intelligence-search"),
    path("extract/", ExtractAPIView.as_view(), name="web-intelligence-extract"),
]