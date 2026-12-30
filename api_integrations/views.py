from django.db import models
from rest_framework import permissions, viewsets

from api_integrations.models import IntegrationConnection
from api_integrations.serializers import IntegrationConnectionSerializer


class IntegrationConnectionViewSet(viewsets.ModelViewSet):
    queryset = IntegrationConnection.objects.all()
    serializer_class = IntegrationConnectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def _company(self):
        return getattr(getattr(self.request.user, "userprofile", None), "company", None)

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        company = self._company()
        return qs.filter(models.Q(company=company) | models.Q(company__isnull=True))

    def perform_create(self, serializer):
        user = self.request.user
        company = self._company()
        serializer.save(company=company, created_by=user)


# ==============================================================================
# STEP 58: DYNAMIC APP MARKETPLACE VIEWS (ADMIN & CUSTOMER)
# ==============================================================================

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from api_integrations.models import MarketplaceApp, CustomerAppInstallation, MarketplaceCategory


@login_required
def marketplace_catalog_view(request):
    """
    Customer App Marketplace Catalog: Browse, filter, connect, and configure apps.
    """
    category_filter = request.GET.get("category", "")
    search_query = request.GET.get("q", "").strip().lower()

    apps = MarketplaceApp.objects.filter(is_published=True)
    if category_filter:
        apps = apps.filter(category=category_filter)
    if search_query:
        apps = apps.filter(name__icontains=search_query)

    installed_apps = CustomerAppInstallation.objects.filter(owner=request.user).select_related("app")
    installed_app_ids = set(installed_apps.values_list("app_id", flat=True))

    categories = MarketplaceCategory.choices

    return render(request, "api_integrations/marketplace_catalog.html", {
        "apps": apps,
        "categories": categories,
        "selected_category": category_filter,
        "search_query": search_query,
        "installed_app_ids": installed_app_ids,
        "installed_count": installed_apps.count(),
        "is_admin": request.user.is_staff or request.user.is_superuser,
    })


@login_required
def customer_connected_apps_view(request):
    """
    Customer portal showing all currently connected apps, credentials status, and sync logs.
    """
    installations = CustomerAppInstallation.objects.filter(owner=request.user).select_related("app")
    return render(request, "api_integrations/customer_connected_apps.html", {
        "installations": installations,
    })


@login_required
def customer_toggle_app_view(request, app_id: str):
    """
    Customer connects or disconnects an authorized app.
    """
    app = get_object_or_404(MarketplaceApp, app_id=app_id, is_published=True)
    inst = CustomerAppInstallation.objects.filter(app=app, owner=request.user).first()

    if inst:
        # Disconnect
        inst.delete()
        messages.info(request, f"Disconnected integration '{app.name}'.")
    else:
        # Connect
        CustomerAppInstallation.objects.create(
            app=app,
            owner=request.user,
            status=CustomerAppInstallation.Status.CONNECTED,
            last_synced_at=timezone.now(),
        )
        messages.success(request, f"Successfully connected integration '{app.name}'!")

    return redirect("api_integrations:marketplace_catalog")


@login_required
def admin_marketplace_manage_view(request):
    """
    Admin-controlled Integration Marketplace Management:
    Allows company admins to create, publish, unpublish, and configure connectors.
    """
    if not (request.user.is_staff or request.user.is_superuser):
        messages.error(request, "Access restricted to System/Company Administrators.")
        return redirect("api_integrations:marketplace_catalog")

    apps = MarketplaceApp.objects.all().order_by("-is_published", "name")

    if request.method == "POST":
        action = request.POST.get("action")
        target_id = request.POST.get("app_id")

        if action == "toggle_publish":
            app = get_object_or_404(MarketplaceApp, id=target_id)
            app.is_published = not app.is_published
            app.save()
            state = "published" if app.is_published else "unpublished"
            messages.info(request, f"App '{app.name}' is now {state}.")
            return redirect("api_integrations:admin_marketplace_manage")

    return render(request, "api_integrations/admin_marketplace_manage.html", {
        "apps": apps,
    })


