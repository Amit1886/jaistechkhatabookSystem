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


GALLERY_CATEGORIES = [
    ("all", "All Templates", "bi-grid-fill"),
    ("recommended", "Recommended", "bi-star-fill"),
    ("social-posts", "Social Media Posts", "bi-share"),
    ("instagram-posts", "Instagram Posts", "bi-instagram"),
    ("stories-reels", "Instagram Stories and Reels", "bi-play-circle"),
    ("youtube-thumbnails", "YouTube Thumbnails", "bi-youtube"),
    ("flyers", "Flyers", "bi-file-earmark-text"),
    ("posters", "Posters", "bi-image"),
    ("restaurant-food", "Restaurant and Food", "bi-cup-hot"),
    ("product-promotions", "Product Promotions", "bi-bag-check"),
    ("sale-discount", "Sale and Discount", "bi-tag"),
    ("events-festivals", "Events and Festivals", "bi-calendar-event"),
    ("business-branding", "Business and Branding", "bi-briefcase"),
    ("web-banners", "Web Banners", "bi-window"),
    ("video-ads", "Video Ads", "bi-camera-video"),
    ("whatsapp-promotions", "WhatsApp Promotions", "bi-whatsapp"),
    ("blank", "Blank Design", "bi-plus-square"),
    ("my-designs", "My Designs", "bi-folder"),
]

CANVAS_SIZE_OPTIONS = [
    ("all", "All Sizes", None, None),
    ("1080x1080", "Instagram Post (1080 × 1080)", 1080, 1080),
    ("1080x1920", "Story / Reel (1080 × 1920)", 1080, 1920),
    ("1280x720", "YouTube Thumbnail (1280 × 720)", 1280, 720),
    ("1080x1350", "Portrait Flyer (1080 × 1350)", 1080, 1350),
    ("1200x630", "Facebook Banner (1200 × 630)", 1200, 630),
]


class DesignTemplateListView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/template_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        request = self.request

        # Ensure seed templates exist if database is fresh
        if not DesignTemplate.objects.filter(is_public=True).exists():
            try:
                from .seed_data import seed_starter_templates
                seed_starter_templates(request.user if request.user.is_superuser else None)
            except Exception as e:
                logger.warning("Auto-seed templates skipped: %s", e)

        media_type = request.GET.get("type", "designs").lower()  # designs | videos
        category_slug = request.GET.get("cat", "all")
        size_filter = request.GET.get("size", "all")
        q = request.GET.get("q", "").strip()
        service_filter = request.GET.get("service", "").strip().lower()
        scope = request.GET.get("scope", "")

        video_templates = []
        page_obj = None

        if media_type == "videos":
            from video_studio.models import VideoStudioTemplate
            vqs = VideoStudioTemplate.objects.filter(is_active=True)
            if not request.user.is_superuser:
                vqs = vqs.filter(Q(visibility="public") | Q(owner=request.user))
            if q:
                vqs = vqs.filter(Q(name__icontains=q) | Q(category__icontains=q) | Q(description__icontains=q))
            if size_filter and size_filter != "all":
                try:
                    w, h = map(int, size_filter.split("x"))
                    vqs = vqs.filter(width=w, height=h)
                except ValueError:
                    pass
            paginator = Paginator(vqs.order_by("-popularity_count", "-updated_at"), 18)
            page_obj = paginator.get_page(request.GET.get("page"))
        else:
            qs = _available_templates(request.user)
            if q:
                qs = qs.filter(Q(title__icontains=q) | Q(category__icontains=q) | Q(subcategory__icontains=q) | Q(tags__icontains=q) | Q(description__icontains=q))

            SERVICE_EXACT = {
                "sales": ["erp-invoice", "erp-tax-invoice", "erp-quotation", "erp-estimate", "erp-sales-order", "erp-sales-voucher", "erp-delivery-challan", "erp-credit-note", "erp-debit-note"],
                "purchase": ["erp-purchase-order", "erp-purchase-bill", "erp-purchase-voucher", "erp-purchase-return", "erp-supplier-receipt", "erp-supplier-statement"],
                "payments": ["erp-customer-receipt", "erp-payment-receipt", "erp-receipt-voucher", "erp-payment-voucher", "erp-cash-voucher", "erp-bank-voucher"],
                "accounting": ["erp-party-ledger", "erp-customer-ledger", "erp-supplier-ledger", "erp-general-ledger", "erp-cash-book", "erp-bank-book", "erp-day-book", "erp-journal-register", "erp-trial-balance", "erp-profit-loss", "erp-balance-sheet"],
                "inventory": ["erp-stock-register", "erp-stock-ledger", "erp-stock-movement", "erp-stock-valuation", "erp-low-stock-report", "erp-product-wise-sales-report"],
                "gst": ["erp-gst-summary", "erp-gstr-1-working", "erp-gstr-3b-working", "erp-tax-register", "erp-sales-register"],
            }
            SERVICE_PREFIX = {"pos": "pos-", "selfcheckout": "sc-", "ecommerce": "ecom-"}
            if service_filter in SERVICE_EXACT:
                qs = qs.filter(category__in=SERVICE_EXACT[service_filter])
            elif service_filter in SERVICE_PREFIX:
                qs = qs.filter(category__startswith=SERVICE_PREFIX[service_filter])
            context["service_filter"] = service_filter
            context["service_pills"] = [
                ("sales", "Sales"), ("purchase", "Purchase"), ("payments", "Payments"),
                ("accounting", "Accounting"), ("inventory", "Inventory"), ("gst", "GST"),
                ("pos", "POS"), ("selfcheckout", "Self-Checkout"), ("ecommerce", "E-Commerce"),
            ]

            # Category filter mapping
            cat_map = {
                "recommended": lambda q_: q_.filter(is_recommended=True),
                "social-posts": lambda q_: q_.filter(Q(category__icontains="Social") | Q(category__icontains="Post") | Q(category__icontains="Instagram")),
                "instagram-posts": lambda q_: q_.filter(Q(category__icontains="Instagram") | Q(category__icontains="Post")),
                "stories-reels": lambda q_: q_.filter(Q(category__icontains="Story") | Q(category__icontains="Reel")),
                "youtube-thumbnails": lambda q_: q_.filter(Q(category__icontains="YouTube") | Q(category__icontains="Thumbnail")),
                "flyers": lambda q_: q_.filter(category__icontains="Flyer"),
                "posters": lambda q_: q_.filter(category__icontains="Poster"),
                "restaurant-food": lambda q_: q_.filter(Q(category__icontains="Restaurant") | Q(category__icontains="Food")),
                "product-promotions": lambda q_: q_.filter(Q(category__icontains="Product") | Q(tags__icontains="product")),
                "sale-discount": lambda q_: q_.filter(Q(category__icontains="Sale") | Q(category__icontains="Discount")),
                "events-festivals": lambda q_: q_.filter(Q(category__icontains="Event") | Q(category__icontains="Festival")),
                "business-branding": lambda q_: q_.filter(Q(category__icontains="Business") | Q(category__icontains="Branding")),
                "web-banners": lambda q_: q_.filter(Q(category__icontains="Banner") | Q(category__icontains="Web")),
                "whatsapp-promotions": lambda q_: q_.filter(Q(category__icontains="WhatsApp") | Q(tags__icontains="whatsapp")),
                "my-designs": lambda q_: q_.filter(owner=request.user),
            }

            if category_slug in cat_map:
                qs = cat_map[category_slug](qs)

            # Dimensions filter
            if size_filter and size_filter != "all":
                try:
                    w, h = map(int, size_filter.split("x"))
                    qs = qs.filter(width=w, height=h)
                except ValueError:
                    pass

            if scope == "favorites":
                qs = qs.filter(favorites__user=request.user)
            elif scope == "popular":
                qs = qs.order_by("-usage_count", "-created_at")
            elif scope == "recommended":
                qs = qs.filter(is_recommended=True).order_by("-usage_count", "-created_at")
            else:
                qs = qs.order_by("-created_at")

            paginator = Paginator(qs.distinct(), 18)
            page_obj = paginator.get_page(request.GET.get("page"))

        favorite_ids = set(DesignTemplateFavorite.objects.filter(user=request.user).values_list("template_id", flat=True))

        from content_studio.erp_catalogue import ERP_CATEGORIES, ERP_DEPARTMENTS, ERP_VARIANTS

        dept_filter = request.GET.get("dept", "all").strip().lower()
        variant_filter = request.GET.get("variant", "all").strip().lower()
        filtered_erp_categories = [
            c for c in ERP_CATEGORIES if dept_filter in ("", "all") or c["department"] == dept_filter
        ]

        context.update({
            "page_obj": page_obj,
            "media_type": media_type,
            "category_slug": category_slug,
            "size_filter": size_filter,
            "q": q,
            "scope": scope,
            "dept_filter": dept_filter,
            "variant_filter": variant_filter,
            "erp_departments": ERP_DEPARTMENTS,
            "erp_categories": filtered_erp_categories,
            "erp_all_categories": ERP_CATEGORIES,
            "erp_variants": ERP_VARIANTS,
            "gallery_categories": GALLERY_CATEGORIES,
            "size_options": CANVAS_SIZE_OPTIONS,
            "favorite_ids": favorite_ids,
            "total_templates_count": DesignTemplate.objects.filter(is_active=True).count(),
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


BLANK_DESIGN_CATEGORIES = [
    ("popular", "Popular", "bi-fire"),
    ("social-media", "Social Media", "bi-share"),
    ("marketing", "Marketing", "bi-megaphone"),
    ("menus", "Menus", "bi-journal-text"),
    ("documents", "Documents", "bi-file-earmark-richtext"),
    ("digital", "Digital", "bi-laptop"),
    ("videos", "Videos", "bi-camera-video"),
    ("online-ads", "Online Ads", "bi-badge-ad"),
]

BLANK_SIZE_PRESETS = [
    {
        "id": "instagram-square",
        "name": "Instagram Post",
        "category": "social-media",
        "popular": True,
        "width": 1080,
        "height": 1080,
        "unit": "px",
        "dimensions_label": "1080 × 1080 px",
        "aspect_ratio": "1/1",
        "description": "Standard square post for Instagram feed & Facebook",
        "icon": "bi-instagram",
        "gradient": "linear-gradient(135deg, #F58529 0%, #DD2A7B 50%, #8134AF 100%)",
    },
    {
        "id": "story",
        "name": "Instagram Story / Reel",
        "category": "social-media",
        "popular": True,
        "width": 1080,
        "height": 1920,
        "unit": "px",
        "dimensions_label": "1080 × 1920 px",
        "aspect_ratio": "9/16",
        "description": "Full-screen vertical story, Reel, TikTok & Shorts",
        "icon": "bi-phone",
        "gradient": "linear-gradient(135deg, #833AB4 0%, #FD1D1D 50%, #FCB045 100%)",
    },
    {
        "id": "youtube-thumbnail",
        "name": "YouTube Thumbnail",
        "category": "videos",
        "popular": True,
        "width": 1280,
        "height": 720,
        "unit": "px",
        "dimensions_label": "1280 × 720 px",
        "aspect_ratio": "16/9",
        "description": "High CTR video cover for YouTube & web streams",
        "icon": "bi-youtube",
        "gradient": "linear-gradient(135deg, #FF0000 0%, #990000 100%)",
    },
    {
        "id": "portrait-flyer",
        "name": "Portrait Flyer",
        "category": "marketing",
        "popular": True,
        "width": 1080,
        "height": 1350,
        "unit": "px",
        "dimensions_label": "1080 × 1350 px",
        "aspect_ratio": "4/5",
        "description": "High-impact 4:5 portrait flyer for social feeds & printing",
        "icon": "bi-file-earmark-text",
        "gradient": "linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%)",
    },
    {
        "id": "poster-print",
        "name": "Poster",
        "category": "documents",
        "popular": False,
        "width": 2480,
        "height": 3508,
        "unit": "print",
        "dimensions_label": 'A4 (8.27" × 11.69" · 2480 × 3508 px @ 300 DPI)',
        "aspect_ratio": "1/1.414",
        "description": "Print-ready high-resolution poster with physical print margins",
        "icon": "bi-printer",
        "gradient": "linear-gradient(135deg, #059669 0%, #047857 100%)",
    },
    {
        "id": "banner-facebook",
        "name": "Banner",
        "category": "online-ads",
        "popular": True,
        "width": 1200,
        "height": 630,
        "unit": "px",
        "dimensions_label": "1200 × 630 px",
        "aspect_ratio": "1.91/1",
        "description": "Landscape social banner, website hero & display ad",
        "icon": "bi-aspect-ratio",
        "gradient": "linear-gradient(135deg, #4F46E5 0%, #3730A3 100%)",
    },
    {
        "id": "album-cover",
        "name": "Album Cover",
        "category": "digital",
        "popular": False,
        "width": 1600,
        "height": 1600,
        "unit": "px",
        "dimensions_label": "1600 × 1600 px",
        "aspect_ratio": "1/1",
        "description": "High-resolution square artwork for music, podcasts & streaming",
        "icon": "bi-disc",
        "gradient": "linear-gradient(135deg, #7C3AED 0%, #5B21B6 100%)",
    },
    {
        "id": "logo-square",
        "name": "Logo",
        "category": "marketing",
        "popular": False,
        "width": 600,
        "height": 600,
        "unit": "px",
        "dimensions_label": "600 × 600 px",
        "aspect_ratio": "1/1",
        "description": "Compact square branding, favicon & corporate emblem",
        "icon": "bi-award",
        "gradient": "linear-gradient(135deg, #EA580C 0%, #C2410C 100%)",
    },
    {
        "id": "restaurant-menu",
        "name": "Restaurant Menu",
        "category": "menus",
        "popular": False,
        "width": 1080,
        "height": 1920,
        "unit": "px",
        "dimensions_label": "1080 × 1920 px",
        "aspect_ratio": "9/16",
        "description": "Digital & WhatsApp contactless food menu layout",
        "icon": "bi-card-list",
        "gradient": "linear-gradient(135deg, #D97706 0%, #B45309 100%)",
    },
]


class ThemesView(LoginRequiredMixin, TemplateView):
    template_name = "content_studio/themes.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        request = self.request
        cat = request.GET.get("cat", "popular").strip()
        q = request.GET.get("q", "").strip()

        # Filter size presets
        presets = BLANK_SIZE_PRESETS
        if cat == "popular":
            presets = [p for p in presets if p["popular"]]
        elif cat != "all":
            presets = [p for p in presets if p["category"] == cat]

        if q:
            q_lower = q.lower()
            presets = [p for p in presets if q_lower in p["name"].lower() or q_lower in p["dimensions_label"].lower() or q_lower in p["description"].lower()]

        # Filter applicable templates for this category or search
        templates_qs = _available_templates(request.user)
        if q:
            templates_qs = templates_qs.filter(
                Q(title__icontains=q) | Q(category__icontains=q) | Q(tags__icontains=q) | Q(description__icontains=q)
            )
        elif cat == "menus":
            templates_qs = templates_qs.filter(Q(category__icontains="Restaurant") | Q(category__icontains="Food"))
        elif cat == "videos":
            templates_qs = templates_qs.filter(Q(category__icontains="YouTube") | Q(category__icontains="Reel"))
        elif cat == "online-ads":
            templates_qs = templates_qs.filter(Q(category__icontains="Sale") | Q(category__icontains="Discount") | Q(category__icontains="Banner"))
        elif cat == "documents":
            templates_qs = templates_qs.filter(Q(category__icontains="Flyer") | Q(category__icontains="Poster") | Q(category__icontains="Corporate"))
        elif cat == "marketing":
            templates_qs = templates_qs.filter(Q(category__icontains="Business") | Q(category__icontains="Product") | Q(category__icontains="Opening"))
        elif cat == "social-media":
            templates_qs = templates_qs.filter(Q(category__icontains="Social") | Q(category__icontains="Instagram") | Q(category__icontains="YouTube"))

        applicable_templates = list(templates_qs.order_by("-usage_count", "-created_at")[:12])

        user_kits = list(BrandKit.objects.filter(owner=request.user).values("name", "primary_color", "secondary_color"))
        context.update({
            "categories": BLANK_DESIGN_CATEGORIES,
            "active_category": cat,
            "q": q,
            "presets": presets,
            "applicable_templates": applicable_templates,
            "palettes": user_kits or [
                {"name": "Classic", "primary": "#0F172A", "secondary": "#F1F5F9"},
                {"name": "Vibrant", "primary": "#FF6B6B", "secondary": "#4ECDC4"},
                {"name": "Minimal", "primary": "#000000", "secondary": "#FFFFFF"},
                {"name": "Ocean", "primary": "#0EA5E9", "secondary": "#0F172A"},
            ],
            "brand_kits": BrandKit.objects.filter(owner=request.user).order_by("-updated_at"),
        })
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


# ─────────────────────────────────────────────────────────────────────────────
#  PHASE 19 — Marketing Intelligence Dashboard
# ─────────────────────────────────────────────────────────────────────────────

class MarketingIntelligenceView(LoginRequiredMixin, TemplateView):
    """
    Phase 19: Marketing Intelligence Engine dashboard.
    Shows campaign performance, source attribution and AI recommendations.
    All metrics are scoped to the authenticated user's company (tenant isolation).
    """
    template_name = "content_studio/intelligence_dashboard.html"

    def _resolve_company(self):
        """
        Resolve the company (tenant) for the current user.
        Checks: request.user.profile.company, then core_settings.CompanySettings.
        Returns None if no company context is available.
        """
        user = self.request.user
        try:
            from core_settings.models import CompanySettings
            # Try common profile patterns
            for attr in ("profile", "employee", "crm_profile"):
                profile = getattr(user, attr, None)
                if profile and hasattr(profile, "company"):
                    co = profile.company
                    if co is not None:
                        return co
            # Superusers default to the first company
            if user.is_superuser:
                return CompanySettings.objects.first()
        except Exception:
            pass
        return None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from .intelligence_engine import (
            calculate_campaign_performance,
            calculate_source_attribution,
            generate_marketing_recommendations,
        )
        from datetime import date, timedelta

        # ── Date / filter params ────────────────────────────────────────────
        try:
            date_from = date.fromisoformat(self.request.GET.get("date_from", ""))
        except (ValueError, TypeError):
            date_from = date.today() - timedelta(days=30)

        try:
            date_to = date.fromisoformat(self.request.GET.get("date_to", ""))
        except (ValueError, TypeError):
            date_to = date.today()

        channel_filter = self.request.GET.get("channel", "").strip().lower()
        campaign_id_filter = self.request.GET.get("campaign_id", "").strip()

        company = self._resolve_company()

        # ── Fetch metrics ───────────────────────────────────────────────────
        try:
            campaign_perf = calculate_campaign_performance(date_from, date_to, company=company)
        except Exception as exc:
            logger.exception("Intelligence engine error in campaign_performance: %s", exc)
            campaign_perf = []

        # Apply channel / campaign_id filters (client-side filters on the result list)
        if channel_filter:
            campaign_perf = [r for r in campaign_perf if r.get("channel", "").lower() == channel_filter]
        if campaign_id_filter and campaign_id_filter.isdigit():
            campaign_perf = [r for r in campaign_perf if r.get("campaign_id") == int(campaign_id_filter)]

        try:
            source_attribution = calculate_source_attribution(company=company)
        except Exception as exc:
            logger.exception("Intelligence engine error in source_attribution: %s", exc)
            source_attribution = []

        try:
            recommendations = generate_marketing_recommendations(company=company)
        except Exception as exc:
            logger.exception("Intelligence engine error in recommendations: %s", exc)
            recommendations = []

        # ── Available channels for filter dropdown ──────────────────────────
        from marketing.models import Campaign as MarketingCampaign
        campaigns_qs = MarketingCampaign.objects.all()
        if company is not None:
            campaigns_qs = campaigns_qs.filter(company=company)
        available_channels = sorted(set(
            c for c in campaigns_qs.values_list("channel", flat=True) if c
        ))
        available_campaigns = list(
            campaigns_qs.values("id", "name").order_by("name")
        )

        # ── Phase 21: Provider connection status ────────────────────────────
        integration_status = []
        try:
            from marketing.models import IntegrationConnection
            qs = IntegrationConnection.objects.all()
            if company is not None:
                qs = qs.filter(company=company)
            for conn in qs.order_by("platform"):
                integration_status.append({
                    "platform": conn.platform,
                    "status": conn.status,
                    "last_synced_at": conn.last_synced_at,
                    "last_error": conn.last_error or "",
                    "ad_account_id": (conn.metadata or {}).get("ad_account_id", ""),
                    "customer_id": (conn.metadata or {}).get("customer_id", ""),
                })
        except Exception as exc:
            logger.warning("Could not fetch integration status: %s", exc)

        context.update({
            "campaign_perf": campaign_perf,
            "source_attribution": source_attribution,
            "recommendations": recommendations,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "channel_filter": channel_filter,
            "campaign_id_filter": campaign_id_filter,
            "available_channels": available_channels,
            "available_campaigns": available_campaigns,
            "company": company,
            "rec_counts": {
                "success": len([r for r in recommendations if r.get("severity") == "success"]),
                "warning": len([r for r in recommendations if r.get("severity") == "warning"]),
                "info": len([r for r in recommendations if r.get("severity") == "info"]),
            },
            "integration_status": integration_status,  # Phase 21: provider connections
        })
        return context


# ─────────────────────────────────────────────────────────────────────────────
#  PHASE 16 — Bulk Creative Factory
# ─────────────────────────────────────────────────────────────────────────────

class BulkCreativeFactoryView(LoginRequiredMixin, TemplateView):
    """
    Phase 16: Bulk Creative Factory — select ERP products and a template,
    then generate one DesignProject per product with auto-bound fields.
    """
    template_name = "content_studio/bulk_factory.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        products = Product.objects.filter(is_active=True).order_by("name")[:200]
        templates = _available_templates(self.request.user).order_by("-usage_count", "-created_at")[:50]
        context.update({
            "products": products,
            "templates": templates,
            "canvas_presets": CANVAS_PRESETS,
        })
        return context


class BulkCreativeGenerateView(LoginRequiredMixin, View):
    """
    Phase 16: POST endpoint — generate DesignProject records for selected products.
    Request body (JSON or form-data):
        template_id: int          — DesignTemplate PK
        product_ids: list[int]    — Product PKs (max 50)
        canvas_preset: str        — optional CANVAS_PRESETS key
    Returns JSON with {generated: [...], errors: [...]}
    """

    MAX_BATCH = 50

    def post(self, request):
        import json as _json
        from .render_engine import render_design, render_project

        # ── Parse input ─────────────────────────────────────────────────────
        try:
            if request.content_type and "application/json" in request.content_type:
                body = _json.loads(request.body)
            else:
                body = request.POST
            template_id = int(body.get("template_id", 0))
            raw_ids = body.get("product_ids", [])
            if isinstance(raw_ids, str):
                raw_ids = [x.strip() for x in raw_ids.split(",") if x.strip()]
            product_ids = [int(x) for x in raw_ids][:self.MAX_BATCH]
            canvas_preset = body.get("canvas_preset", "instagram-square")
        except (ValueError, TypeError, _json.JSONDecodeError) as exc:
            return JsonResponse({"error": f"Invalid request: {exc}"}, status=400)

        template = get_object_or_404(DesignTemplate, pk=template_id, is_active=True)
        products = Product.objects.filter(pk__in=product_ids, is_active=True)

        preset = CANVAS_PRESETS.get(canvas_preset, ("Instagram Square", 1080, 1080))
        width, height = preset[1], preset[2]

        generated = []
        errors = []

        for product in products:
            try:
                # Create DesignProject
                project = DesignProject.objects.create(
                    owner=request.user,
                    title=f"{product.name} — {template.title}",
                    template=template,
                    status="draft",
                    canvas_width=width,
                    canvas_height=height,
                    metadata={
                        "product_id": product.pk,
                        "product_name": product.name,
                        "bulk_factory": True,
                        "canvas_preset": canvas_preset,
                    },
                )
                # Bind product fields to template elements
                scene_data = template.scene_data or {}
                for elem in scene_data.get("elements", []):
                    tag = (elem.get("tag") or elem.get("name") or "").lower()
                    bound_value = None
                    if "name" in tag or "title" in tag:
                        bound_value = product.name
                    elif "price" in tag:
                        bound_value = str(product.price) if hasattr(product, "price") else ""
                    elif "desc" in tag:
                        bound_value = getattr(product, "description", "") or ""
                    elif "sku" in tag or "code" in tag:
                        bound_value = getattr(product, "sku", "") or getattr(product, "code", "") or ""
                    if bound_value is not None:
                        DesignElement.objects.create(
                            project=project,
                            element_type=elem.get("type", "text"),
                            position_x=elem.get("x", 0),
                            position_y=elem.get("y", 0),
                            width=elem.get("width", 200),
                            height=elem.get("height", 50),
                            content={"text": bound_value, "bound_field": tag},
                        )

                # Try thumbnail render (best-effort)
                try:
                    pdata = render_project(project)
                    png_bytes = render_design(pdata, "PNG")
                    thumb_size = len(png_bytes)
                except Exception:
                    thumb_size = 0

                generated.append({
                    "project_id": project.pk,
                    "product_id": product.pk,
                    "product_name": product.name,
                    "title": project.title,
                    "thumbnail_bytes": thumb_size,
                })
            except Exception as exc:
                logger.exception("Bulk factory error for product %s: %s", product.pk, exc)
                errors.append({"product_id": product.pk, "error": str(exc)})

        return JsonResponse({
            "generated": generated,
            "errors": errors,
            "total": len(generated),
            "failed": len(errors),
        })


from django.contrib.auth.decorators import login_required as _login_required
from django.views.decorators.http import require_POST as _require_POST


@_login_required
@_require_POST
def assign_channel_screen_view(request, pk):
    from django.db import OperationalError
    from django.http import JsonResponse
    from content_studio.channel_runtime import (
        assign_channel_screen_design,
        unassign_channel_screen_design,
        _run_with_sqlite_lock_retry,
    )

    channel = (request.POST.get("channel") or "").strip().lower()
    action = (request.POST.get("action") or "assign").strip().lower()
    try:
        if action == "unassign":
            proj = _run_with_sqlite_lock_retry(lambda: unassign_channel_screen_design(channel, pk, request.user))
            return JsonResponse({"ok": True, "action": "unassign", "channel": channel, "project_id": proj.id})
        proj = _run_with_sqlite_lock_retry(lambda: assign_channel_screen_design(channel, pk, request.user))
        return JsonResponse({"ok": True, "action": "assign", "channel": channel, "project_id": proj.id})
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    except PermissionError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=403)
    except OperationalError as exc:
        from django.db import connection
        msg = str(exc).lower()
        if connection.vendor == "sqlite" and ("locked" in msg or "busy" in msg):
            logger.warning("SQLite lock exhaustion during legacy channel assignment for project=%s channel=%s", pk, channel)
            return JsonResponse({
                "ok": False,
                "error": "database_temporarily_unavailable",
                "message": "Database is temporarily busy. Please try again.",
                "retryable": True,
            }, status=503)
        raise
    except Exception:
        return JsonResponse({"ok": False, "error": "Project not found or inaccessible"}, status=404)


@_login_required
def design_versions_list_view(request, pk):
    from django.http import JsonResponse
    from content_studio.models import DesignProject, DesignVersion

    project = DesignProject.objects.filter(pk=pk, owner=request.user).first()
    if not project:
        return JsonResponse({"ok": False, "error": "Project not found"}, status=404)
    versions = [
        {
            "id": v.id,
            "version_number": v.version_number,
            "note": v.note or "",
            "created_at": v.created_at.strftime("%Y-%m-%d %H:%M") if v.created_at else "",
            "created_by": getattr(v.created_by, "username", "") if v.created_by else "",
            "snapshot": v.snapshot or {},
        }
        for v in DesignVersion.objects.filter(project=project).select_related("created_by").order_by("-version_number", "-id")[:30]
    ]
    return JsonResponse({"ok": True, "versions": versions})


@_login_required
def unified_assignment_status_view(request):
    from django.http import JsonResponse
    from content_studio.models import DesignProject
    from content_studio.unified_assignment import ALL_ASSIGNMENT_TARGETS, get_assignment_status

    statuses = {}
    for target in ALL_ASSIGNMENT_TARGETS:
        statuses[target] = get_assignment_status(target, user=request.user)

    template_id = request.GET.get("template_id")
    resolved_project_id = None
    if template_id and str(template_id).isdigit():
        proj = DesignProject.objects.filter(owner=request.user, metadata__template_id=int(template_id)).order_by("-updated_at").first()
        if proj:
            resolved_project_id = proj.id
    return JsonResponse({"ok": True, "targets": statuses, "resolved_project_id": resolved_project_id})


@_login_required
@_require_POST
def unified_assignment_mutate_view(request):
    from django.db import OperationalError
    from django.http import JsonResponse
    from content_studio.models import DesignProject
    from content_studio.unified_assignment import assign_design_to_target, unassign_design_from_target

    action = (request.POST.get("action") or "assign").strip().lower()
    target = (request.POST.get("target") or "").strip().lower()
    project_id = request.POST.get("project_id")
    template_id = request.POST.get("template_id")

    try:
        if action == "unassign":
            res = unassign_design_from_target(target, user=request.user)
            return JsonResponse(res, status=200 if res.get("success") else 400)

        pid = int(project_id) if project_id and str(project_id).isdigit() else None
        if not pid and template_id and str(template_id).isdigit():
            proj = DesignProject.objects.filter(owner=request.user, metadata__template_id=int(template_id)).order_by("-updated_at").first()
            pid = proj.id if proj else None
        if not pid:
            return JsonResponse({
                "success": False,
                "error": "No DesignProject found for this template. Click 'Use Template' first to create an editable project.",
            }, status=400)

        res = assign_design_to_target(target, pid, user=request.user)
        return JsonResponse(res, status=200 if res.get("success") else 400)
    except ValueError as exc:
        return JsonResponse({"success": False, "error": str(exc)}, status=400)
    except PermissionError as exc:
        return JsonResponse({"success": False, "error": str(exc)}, status=403)
    except OperationalError as exc:
        from django.db import connection
        msg = str(exc).lower()
        if connection.vendor == "sqlite" and ("locked" in msg or "busy" in msg):
            logger.warning("SQLite lock exhaustion during unified assignment mutation for target=%s", target)
            return JsonResponse({
                "success": False,
                "error": "database_temporarily_unavailable",
                "message": "Database is temporarily busy. Please try again.",
                "retryable": True,
            }, status=503)
        raise
