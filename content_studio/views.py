from __future__ import annotations

import json
import logging
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from django.views import View
from django.views.generic import TemplateView

from commerce.models import Product
from .models import (BrandKit, DesignElement, DesignFont, DesignIcon, DesignProject, DesignSticker, DesignTemplate, DesignTemplateFavorite, DesignVersion, SocialPublishAttempt, StudioMediaAsset)
from .services import (
    MAX_CANVAS_SIZE,
    MIN_CANVAS_SIZE,
    create_design_project,
    create_project_from_template,
    duplicate_design_project,
    get_default_brand_kit,
    restore_design_version,
)
from .ai_assistant import generate_ai_suggestions

logger = logging.getLogger(__name__)

CANVAS_PRESETS = {
    "instagram-square": ("Instagram Square", 1080, 1080),
    "instagram-portrait": ("Instagram Portrait", 1080, 1350),
    "story": ("Story / Reel", 1080, 1920),
    "facebook-post": ("Facebook Post", 1200, 630),
    "youtube-thumbnail": ("YouTube Thumbnail", 1920, 1080),
    "a4-poster": ("A4 Poster", 2480, 3508),
}
TEMPLATE_CATEGORIES = (
    "Instagram Post", "Instagram Story", "Instagram Reel", "Facebook Post",
    "Facebook Story", "YouTube Thumbnail", "YouTube Shorts", "YouTube Banner",
    "WhatsApp Status", "LinkedIn", "Pinterest", "X/Twitter", "Poster", "Flyer",
    "Brochure", "Menu", "Invitation", "Business Advertisement", "Product Advertisement",
    "Festival", "Sale/Offer", "Real Estate", "Education", "Restaurant", "Retail",
    "Salon", "Gym", "Coaching", "Corporate",
)
MAX_IMAGE_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_VIDEO_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_MEDIA_PIXELS = 20_000_000


def _available_templates(user):
    queryset = DesignTemplate.objects.filter(is_active=True).select_related("owner")
    if user.is_superuser:
        return queryset
    return queryset.filter(Q(is_public=True) | Q(owner=user))


def _visible_template_or_404(request, pk):
    return get_object_or_404(_available_templates(request.user), pk=pk)


def _template_tags(value):
    if isinstance(value, list):
        return [str(item).strip()[:50] for item in value if str(item).strip()]
    return [item.strip()[:50] for item in str(value or "").split(",") if item.strip()]


def _media_asset_payload(asset):
    return {
        "id": asset.pk,
        "name": asset.name,
        "url": asset.file.url if asset.file else "",
        "media_type": asset.media_type,
        "content_type": asset.content_type,
        "file_size": asset.file_size,
        "created_at": asset.created_at.isoformat(),
    }


def _product_media_payload(request):
    queryset = Product.objects.all() if request.user.is_superuser else Product.objects.filter(owner=request.user)
    payload = []
    for product in queryset.exclude(image="").order_by("name")[:100]:
        if product.image:
            payload.append({"id": product.pk, "name": product.name, "url": product.image.url, "price": str(product.price)})
    return payload


def _validate_studio_upload(upload):
    if not upload or not getattr(upload, "name", ""):
        raise ValueError("Select a media file first.")
    extension = Path(upload.name).suffix.lower()
    content_type = str(getattr(upload, "content_type", "") or "").lower()
    file_size = int(getattr(upload, "size", 0) or 0)
    if extension == ".svg" or content_type == "image/svg+xml":
        if file_size > MAX_IMAGE_UPLOAD_BYTES:
            raise ValueError("SVG files must be 10 MB or smaller.")
        raw = upload.read()
        upload.seek(0)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("SVG files must be valid UTF-8.") from error
        lowered = text.lower()
        blocked = ("<script", "<foreignobject", "javascript:", " onload=", " onclick=", " onerror=")
        if "<svg" not in lowered or any(token in lowered for token in blocked):
            raise ValueError("The SVG contains unsupported active content.")
        return StudioMediaAsset.MediaType.SVG
    if extension in {".mp4", ".webm"} and content_type in {"video/mp4", "video/webm", "application/octet-stream"}:
        if file_size > MAX_VIDEO_UPLOAD_BYTES:
            raise ValueError("Videos must be 50 MB or smaller.")
        return StudioMediaAsset.MediaType.VIDEO
    if file_size > MAX_IMAGE_UPLOAD_BYTES:
        raise ValueError("Images must be 10 MB or smaller.")
    try:
        image = Image.open(upload)
        image.verify()
        upload.seek(0)
        image = Image.open(upload)
        width, height = image.size
        upload.seek(0)
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ValueError("Upload a valid image, SVG, MP4, or WebM file.") from error
    if width < 1 or height < 1 or width * height > MAX_MEDIA_PIXELS:
        raise ValueError("Image dimensions are too large for the Studio.")
    return StudioMediaAsset.MediaType.IMAGE
def _owned_project(request, pk):
    return get_object_or_404(DesignProject, pk=pk, owner=request.user)


def _owned_brand_kit(request, pk):
    return get_object_or_404(BrandKit, pk=pk, owner=request.user)


def _owned_product(request, pk):
    products = Product.objects.all() if request.user.is_superuser else Product.objects.filter(owner=request.user)
    return get_object_or_404(products, pk=pk)


def _require_template_permission(request, action):
    if not request.user.has_perm(f"content_studio.{action}_designtemplate"):
        raise PermissionDenied("You do not have permission to manage Studio templates.")


def _canvas_dimensions(request, *, fallback=(1080, 1080)):
    try:
        width = int(request.POST.get("width", fallback[0]))
        height = int(request.POST.get("height", fallback[1]))
    except (TypeError, ValueError):
        messages.error(request, "Canvas width and height must be whole numbers.")
        return None
    if not (MIN_CANVAS_SIZE <= width <= MAX_CANVAS_SIZE and MIN_CANVAS_SIZE <= height <= MAX_CANVAS_SIZE):
        messages.error(request, f"Canvas dimensions must be between {MIN_CANVAS_SIZE} and {MAX_CANVAS_SIZE} pixels.")
        return None
    return width, height


def _selected_brand_kit(request):
    brand_kit_id = request.POST.get("brand_kit")
    if brand_kit_id:
        return _owned_brand_kit(request, brand_kit_id)
    return get_default_brand_kit(request.user)


def _template_form_context(request, *, values=None):
    return {"values": values or {}}


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["recent_projects"] = DesignProject.objects.filter(owner=self.request.user).order_by("-updated_at")[:6]
        context["templates"] = _available_templates(self.request.user).order_by("-created_at")[:8]
        context["brand_kits"] = BrandKit.objects.filter(owner=self.request.user).order_by("-updated_at")[:3]
        context["project_count"] = DesignProject.objects.filter(owner=self.request.user).count()
        context["published_count"] = DesignProject.objects.filter(owner=self.request.user, status="published").count()
        context["presets"] = CANVAS_PRESETS
        return context


class DesignProjectListView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/design_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = DesignProject.objects.filter(owner=self.request.user).order_by("-updated_at")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        paginator = Paginator(qs, 12)
        context["page_obj"] = paginator.get_page(self.request.GET.get("page"))
        context["status_filter"] = status
        return context


class DesignProjectCreateView(LoginRequiredMixin, View):
    def get(self, request):
        label, width, height = CANVAS_PRESETS.get(request.GET.get("preset"), ("Custom size", 1080, 1080))
        return render(
            request,
            "content_studio/design_form.html",
            {
                "initial_title": f"{label} design" if request.GET.get("preset") else "",
                "initial_width": width,
                "initial_height": height,
                "active_preset": request.GET.get("preset", ""),
                "presets": CANVAS_PRESETS,
                "brand_kits": BrandKit.objects.filter(owner=request.user).order_by("-updated_at"),
            },
        )

    def post(self, request):
        title = request.POST.get("title", "").strip()
        dimensions = _canvas_dimensions(request)
        if not title or dimensions is None:
            if not title:
                messages.error(request, "Design title is required.")
            return redirect("content_studio:design_create")
        width, height = dimensions
        project = create_design_project(
            title=title,
            owner=request.user,
            brand_kit=_selected_brand_kit(request),
            width=width,
            height=height,
            background_color=request.POST.get("background_color", "#FFFFFF")[:7],
        )
        messages.success(request, "Design created. You can now edit and save it.")
        return redirect("content_studio:design_editor", pk=project.pk)


class DesignProjectDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        project = _owned_project(request, pk)
        elements = list(project.elements.values("id", "element_type", "x", "y", "width", "height", "rotation", "opacity", "content", "style", "z_index"))
        pages = list(project.pages.values("id", "name", "width", "height", "order"))
        context = {
            "project": project,
            "elements": elements,
            "pages": pages,
            "versions": project.versions.order_by("-created_at"),
            "elements_json": json.dumps(elements),
            "pages_json": json.dumps(pages),
        }
        return render(request, "content_studio/design_detail.html", context)


class DesignProjectEditView(LoginRequiredMixin, View):
    def get(self, request, pk):
        project = _owned_project(request, pk)
        return render(request, "content_studio/design_edit.html", {"project": project})

    def post(self, request, pk):
        project = _owned_project(request, pk)
        project.title = request.POST.get("title", project.title).strip() or project.title
        project.status = request.POST.get("status", project.status)
        project.save(update_fields=["title", "status", "updated_at"])
        messages.success(request, "Design project updated successfully.")
        return redirect("content_studio:design_detail", pk=project.pk)


class DesignProjectDuplicateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        duplicate = duplicate_design_project(project=_owned_project(request, pk), owner=request.user)
        messages.success(request, "A complete editable copy was created.")
        return redirect("content_studio:design_editor", pk=duplicate.pk)


class DesignProjectDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        _owned_project(request, pk).delete()
        messages.success(request, "Design project deleted successfully.")
        return redirect("content_studio:design_list")


class DesignProjectRestoreVersionView(LoginRequiredMixin, View):
    def post(self, request, pk, version_id):
        project = _owned_project(request, pk)
        version = get_object_or_404(DesignVersion, pk=version_id, project=project)
        restore_design_version(project=project, version=version)
        messages.success(request, f"Design restored to {version.version_number}.")
        return redirect("content_studio:design_editor", pk=project.pk)


class DesignProjectResizeView(LoginRequiredMixin, View):
    def post(self, request, pk):
        project = _owned_project(request, pk)
        dimensions = _canvas_dimensions(request, fallback=(project.width, project.height))
        if dimensions is None:
            return HttpResponseBadRequest("Invalid canvas dimensions.")
        project.width, project.height = dimensions
        project.save(update_fields=["width", "height", "updated_at"])
        return JsonResponse({"status": "ok", "width": project.width, "height": project.height})


class DesignProjectPublishView(LoginRequiredMixin, View):
    def post(self, request, pk):
        project = _owned_project(request, pk)
        project.status = "published"
        project.published_at = timezone.now()
        project.save(update_fields=["status", "published_at", "updated_at"])
        messages.success(request, "Design marked as published.")
        return redirect("content_studio:design_detail", pk=project.pk)


class DesignProjectExportView(LoginRequiredMixin, View):
    def get(self, request, pk):
        project = _owned_project(request, pk)
        data = {
            "title": project.title,
            "width": project.width,
            "height": project.height,
            "elements": list(project.elements.values()),
        }
        response = JsonResponse(data)
        response["Content-Disposition"] = f'attachment; filename="{project.title}.json"'
        return response


class DesignProjectPngExportView(LoginRequiredMixin, View):
    def get(self, request, pk, export_format="png"):
        project = _owned_project(request, pk)
        normalized = str(export_format or "png").lower()
        if normalized == "jpeg":
            normalized = "jpg"
        content_types = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
        if normalized not in content_types:
            return HttpResponseBadRequest("Supported export formats are PNG, JPG, and WebP.")
        from .render_engine import RenderError, render_design, render_project
        try:
            image = render_design(render_project(project), image_format=normalized)
        except RenderError as error:
            messages.error(request, str(error))
            return redirect("content_studio:design_detail", pk=project.pk)
        response = HttpResponse(image, content_type=content_types[normalized])
        response["Content-Disposition"] = f'attachment; filename="{slugify(project.title) or "design"}.{normalized}"'
        return response

class DesignProjectCreateFromProductView(LoginRequiredMixin, View):
    def get(self, request, pk):
        product = _owned_product(request, pk)
        return render(request, "content_studio/design_from_product.html", {"product": product, "presets": CANVAS_PRESETS, "brand_kits": BrandKit.objects.filter(owner=request.user).order_by("-updated_at")})

    def post(self, request, pk):
        product = _owned_product(request, pk)
        dimensions = _canvas_dimensions(request)
        if dimensions is None:
            return redirect("content_studio:design_create_from_product", pk=product.pk)
        width, height = dimensions
        title = request.POST.get("title", "").strip() or f"Design for {product.name}"
        image_url = product.image.url if product.image else ""
        project = create_design_project(
            title=title,
            owner=request.user,
            brand_kit=_selected_brand_kit(request),
            width=width,
            height=height,
            metadata={
                "source": {"type": "commerce_product", "product_id": product.pk},
                "variables": {
                    "product_name": product.name,
                    "product_image": image_url,
                    "price": str(product.price),
                    "stock": product.stock,
                    "sku": product.sku,
                },
            },
        )
        project.elements.bulk_create(
            [
                DesignElement(project=project, element_type="text", x=72, y=72, width=width - 144, height=120, content=product.name, style={"font_size": 56, "font_weight": "700", "text_align": "left"}, z_index=1),
                DesignElement(project=project, element_type="text", x=72, y=210, width=420, height=90, content=f"₹{product.price}", style={"font_size": 44, "font_weight": "700", "color": "#0F766E", "text_align": "left"}, z_index=2),
            ]
            + ([DesignElement(project=project, element_type="image", x=width * 0.52, y=height * 0.18, width=width * 0.38, height=height * 0.56, content=image_url, style={}, z_index=1)] if image_url else [])
        )
        messages.success(request, "Product details were added to a new editable design.")
        return redirect("content_studio:design_editor", pk=project.pk)


class DesignTemplateListView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/template_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        request = self.request
        qs = _available_templates(request.user)
        filters = {key: request.GET.get(key, "").strip() for key in ("q", "category", "subcategory", "tag", "orientation", "industry", "language", "tier", "scope")}
        filters["scope"] = filters["scope"] or "recent"
        if filters["q"]:
            qs = qs.filter(Q(title__icontains=filters["q"]) | Q(category__icontains=filters["q"]) | Q(subcategory__icontains=filters["q"]) | Q(tags__icontains=filters["q"]))
        for field in ("category", "subcategory", "orientation", "industry", "language"):
            if filters[field]:
                qs = qs.filter(**{field: filters[field]})
        if filters["tag"]:
            qs = qs.filter(tags__icontains=filters["tag"])
        if filters["tier"] == "free":
            qs = qs.filter(is_premium=False)
        elif filters["tier"] == "premium":
            qs = qs.filter(is_premium=True)
        if filters["scope"] == "favorites":
            qs = qs.filter(favorites__user=request.user)
        elif filters["scope"] == "mine":
            qs = qs.filter(owner=request.user)
        elif filters["scope"] == "popular":
            qs = qs.order_by("-usage_count", "-created_at")
        elif filters["scope"] == "recommended":
            qs = qs.filter(is_recommended=True).order_by("-usage_count", "-created_at")
        else:
            qs = qs.order_by("-created_at")
        visible = _available_templates(request.user)
        context.update({
            "page_obj": Paginator(qs.distinct(), 18).get_page(request.GET.get("page")),
            "filters": filters,
            "categories": sorted(set(visible.values_list("category", flat=True)) | set(TEMPLATE_CATEGORIES)),
            "subcategories": sorted(set(visible.exclude(subcategory="").values_list("subcategory", flat=True))),
            "industries": sorted(set(visible.exclude(industry="").values_list("industry", flat=True))),
            "languages": sorted(set(visible.exclude(language="").values_list("language", flat=True))),
            "favorite_ids": set(DesignTemplateFavorite.objects.filter(user=request.user).values_list("template_id", flat=True)),
        })
        return context

class DesignTemplateCreateView(LoginRequiredMixin, View):
    def get(self, request):
        _require_template_permission(request, "add")
        return render(request, "content_studio/template_form.html", _template_form_context(request, values={"categories": TEMPLATE_CATEGORIES}))

    def post(self, request):
        _require_template_permission(request, "add")
        title = request.POST.get("title", "").strip()
        category = request.POST.get("category", "General").strip()[:100] or "General"
        thumbnail = request.FILES.get("thumbnail")
        config_text = request.POST.get("config", "").strip()
        values = {"title": title, "category": category, "config": config_text, "categories": TEMPLATE_CATEGORIES}
        if not title or not thumbnail:
            messages.error(request, "Title and a template thumbnail are required.")
            return render(request, "content_studio/template_form.html", _template_form_context(request, values=values), status=400)
        try:
            _validate_studio_upload(thumbnail)
            config = json.loads(config_text) if config_text else {}
        except (ValueError, json.JSONDecodeError) as error:
            messages.error(request, str(error))
            return render(request, "content_studio/template_form.html", _template_form_context(request, values=values), status=400)
        if not isinstance(config, dict):
            messages.error(request, "Template configuration must be a structured JSON object.")
            return render(request, "content_studio/template_form.html", _template_form_context(request, values=values), status=400)
        try:
            width, height = int(request.POST.get("width", 1080) or 1080), int(request.POST.get("height", 1080) or 1080)
        except ValueError:
            width, height = 0, 0
        if not (MIN_CANVAS_SIZE <= width <= MAX_CANVAS_SIZE and MIN_CANVAS_SIZE <= height <= MAX_CANVAS_SIZE):
            messages.error(request, "Template dimensions are outside the allowed range.")
            return render(request, "content_studio/template_form.html", _template_form_context(request, values=values), status=400)
        template = DesignTemplate.objects.create(
            title=title[:200], owner=request.user, category=category,
            subcategory=request.POST.get("subcategory", "").strip()[:100],
            tags=_template_tags(request.POST.get("tags", "")),
            industry=request.POST.get("industry", "").strip()[:100],
            language=request.POST.get("language", "en").strip()[:16] or "en",
            orientation="square" if width == height else ("landscape" if width > height else "portrait"),
            width=width, height=height, thumbnail=thumbnail, config=config,
            is_public=request.user.is_superuser and request.POST.get("is_public") == "on",
            is_premium=request.user.is_superuser and request.POST.get("is_premium") == "on",
            is_recommended=request.user.is_superuser and request.POST.get("is_recommended") == "on",
        )
        messages.success(request, "Editable structured template created.")
        return redirect("content_studio:template_detail", pk=template.pk)


class DesignTemplateDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        template = _visible_template_or_404(request, pk)
        return render(request, "content_studio/template_detail.html", {"template": template, "is_favorite": DesignTemplateFavorite.objects.filter(user=request.user, template=template).exists()})


class DesignTemplateUseView(LoginRequiredMixin, View):
    def post(self, request, pk):
        template = _visible_template_or_404(request, pk)
        project = create_project_from_template(template=template, owner=request.user, brand_kit=get_default_brand_kit(request.user))
        DesignTemplate.objects.filter(pk=template.pk).update(usage_count=F("usage_count") + 1)
        messages.success(request, "Template applied to a new editable design.")
        return redirect("content_studio:design_editor", pk=project.pk)


class DesignTemplateFavoriteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        template = _visible_template_or_404(request, pk)
        favorite, created = DesignTemplateFavorite.objects.get_or_create(user=request.user, template=template)
        if not created:
            favorite.delete()
            active = False
        else:
            active = True
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"favorite": active})
        return redirect(request.POST.get("next") or "content_studio:template_list")


class DesignTemplateDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        template = _visible_template_or_404(request, pk)
        if template.owner_id != request.user.id and not request.user.has_perm("content_studio.delete_designtemplate"):
            raise PermissionDenied("You cannot delete another user's template.")
        template.delete()
        messages.success(request, "Template deleted successfully.")
        return redirect("content_studio:template_list")

class BrandKitListView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/brand_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["brand_kits"] = BrandKit.objects.filter(owner=self.request.user).order_by("-is_default", "-updated_at")
        return context


class BrandKitCreateView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, "content_studio/brand_form.html")

    def post(self, request):
        name = request.POST.get("name", "").strip()
        if not name:
            messages.error(request, "Brand kit name is required.")
            return redirect("content_studio:brand_create")
        brand_kit = BrandKit.objects.create(
            name=name,
            owner=request.user,
            primary_color=request.POST.get("primary_color", "#000000")[:7],
            secondary_color=request.POST.get("secondary_color", "#FFFFFF")[:7],
            font_family=request.POST.get("font_family", "Arial").strip()[:100] or "Arial",
            is_default=not BrandKit.objects.filter(owner=request.user, is_default=True).exists(),
        )
        if request.FILES.get("logo"):
            brand_kit.logo = request.FILES["logo"]
            brand_kit.save(update_fields=["logo", "updated_at"])
        messages.success(request, "Brand kit created successfully.")
        return redirect("content_studio:brand_detail", pk=brand_kit.pk)


class BrandKitDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        return render(request, "content_studio/brand_detail.html", {"brand_kit": _owned_brand_kit(request, pk)})


class StudioQrCodeView(LoginRequiredMixin, View):
    def get(self, request):
        payload = request.GET.get("data", "")[:2048]
        try:
            size = max(32, min(int(request.GET.get("size", 200)), 1024))
            from .qr_generator import generate_qr
            image = generate_qr(payload, size)
        except (TypeError, ValueError):
            return HttpResponseBadRequest("A QR code needs valid content.")
        return HttpResponse(image, content_type="image/png")

class StudioMediaLibraryView(LoginRequiredMixin, View):
    def get(self, request):
        assets = StudioMediaAsset.objects.filter(owner=request.user)[:100]
        return JsonResponse({"assets": [_media_asset_payload(asset) for asset in assets], "products": _product_media_payload(request)})


class StudioMediaUploadView(LoginRequiredMixin, View):
    def post(self, request):
        upload = request.FILES.get("file")
        try:
            media_type = _validate_studio_upload(upload)
        except ValueError as error:
            return JsonResponse({"detail": str(error)}, status=400)
        asset = StudioMediaAsset.objects.create(
            owner=request.user,
            name=Path(upload.name).stem[:200] or "Studio media",
            file=upload,
            media_type=media_type,
            content_type=str(getattr(upload, "content_type", ""))[:100],
            file_size=int(getattr(upload, "size", 0) or 0),
        )
        return JsonResponse({"asset": _media_asset_payload(asset)}, status=201)


class StudioMediaDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        asset = get_object_or_404(StudioMediaAsset, pk=pk, owner=request.user)
        if asset.file:
            asset.file.delete(save=False)
        asset.delete()
        return JsonResponse({"status": "deleted"})

class DesignEditorView(LoginRequiredMixin, View):
    def get(self, request, pk):
        project = get_object_or_404(
            DesignProject.objects.select_related("brand_kit").prefetch_related("elements", "pages"),
            pk=pk,
            owner=request.user,
        )
        scene = {
            "project": {"id": project.pk, "title": project.title, "width": project.width, "height": project.height, "background_color": project.background_color, "status": project.status},
            "elements": list(project.elements.values("id", "element_type", "x", "y", "width", "height", "rotation", "opacity", "content", "style", "z_index")),
            "pages": list(project.pages.values("id", "name", "width", "height", "order")),
            "brand_kit": {"primary_color": project.brand_kit.primary_color, "secondary_color": project.brand_kit.secondary_color, "font_family": project.brand_kit.font_family} if project.brand_kit else None,
        }
        scene_text = " ".join(str(item.get("content", "")).strip() for item in scene["elements"] if str(item.get("content", "")).strip())
        templates = _available_templates(request.user).values("id", "title", "category", "width", "height", "orientation", "config", "thumbnail", "is_premium")
        context = {
            "project": project,
            "scene": scene,
            "scene_text": scene_text,
            "fonts": list(DesignFont.objects.filter(is_active=True).values("name", "family")),
            "icons": list(DesignIcon.objects.filter(is_active=True).values("name", "svg_content", "tags")),
            "stickers": list(DesignSticker.objects.filter(is_active=True).values("id", "name", "tags", "image")),
            "templates": list(templates),
            "media_assets": [_media_asset_payload(asset) for asset in StudioMediaAsset.objects.filter(owner=request.user)[:100]],
            "product_media": _product_media_payload(request),
        }
        return render(request, "content_studio/editor.html", context)

class LegacyStudioEditorRedirectView(LoginRequiredMixin, View):
    """Compatibility entry point for the historical /content-studio/editor/ URL."""
    def get(self, request):
        project = DesignProject.objects.filter(owner=request.user).order_by("-updated_at").first()
        if project:
            return redirect("content_studio:design_editor", pk=project.pk)
        return redirect("content_studio:design_create")


class LegacyStudioProjectEditorRedirectView(LoginRequiredMixin, View):
    def get(self, request, pk):
        try:
            project = _owned_project(request, pk)
        except Http404:
            return redirect("content_studio:design_list")
        return redirect("content_studio:design_editor", pk=project.pk)

class DesignAdvancedEditorView(LoginRequiredMixin, View):
    def get(self, request, pk):
        _owned_project(request, pk)
        return redirect("content_studio:design_editor", pk=pk)


class ThemesView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/themes.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_kits = list(BrandKit.objects.filter(owner=self.request.user).values("name", "primary_color", "secondary_color"))
        context["palettes"] = user_kits or [
            {"name": "Classic", "primary": "#0F172A", "secondary": "#F1F5F9"},
            {"name": "Vibrant", "primary": "#FF6B6B", "secondary": "#4ECDC4"},
            {"name": "Minimal", "primary": "#000000", "secondary": "#FFFFFF"},
            {"name": "Ocean", "primary": "#0EA5E9", "secondary": "#0F172A"},
        ]
        return context


class SocialPublishView(LoginRequiredMixin, View):
    def get(self, request, pk):
        project = _owned_project(request, pk)
        attempts = list(
            SocialPublishAttempt.objects.filter(project=project, owner=request.user)
            .values("id", "platform", "caption", "status", "error_message", "created_at", "updated_at")[:20]
        )
        for a in attempts:
            if a.get("created_at"):
                a["created_at"] = a["created_at"].isoformat()
            if a.get("updated_at"):
                a["updated_at"] = a["updated_at"].isoformat()
        return JsonResponse({"attempts": attempts})

    def post(self, request, pk):
        project = _owned_project(request, pk)
        platform = (request.POST.get("platform") or "").strip().lower()[:40]
        caption = request.POST.get("caption", "").strip()[:5000]
        schedule_time = request.POST.get("schedule_time", "").strip()
        status = "scheduled" if schedule_time else "blocked"
        error_msg = (
            f"Scheduled for {schedule_time}. Provider queue pending."
            if schedule_time
            else "No publishing provider is configured for this platform."
        )
        attempt = SocialPublishAttempt.objects.create(
            project=project,
            owner=request.user,
            platform=platform or "unknown",
            caption=caption,
            status=status,
            error_message=error_msg,
        )
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.headers.get("accept") == "application/json":
            return JsonResponse({
                "status": "ok",
                "attempt": {
                    "id": attempt.pk,
                    "platform": attempt.platform,
                    "status": attempt.status,
                    "error_message": attempt.error_message,
                }
            })
        messages.warning(request, f"Publish request recorded as {status} ({attempt.platform}). Connect a provider before publishing.")
        return redirect("content_studio:design_detail", pk=project.pk)


class StudioAISuggestionsView(LoginRequiredMixin, View):
    def get(self, request, pk):
        project = _owned_project(request, pk)
        goal = request.GET.get("goal", "general")
        tone = request.GET.get("tone", "engaging")
        language = request.GET.get("language", "en")
        return JsonResponse({
            "suggestions": generate_ai_suggestions(project.pk, goal=goal, tone=tone, language=language)
        })


class StudioSPAView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/spa.html"
