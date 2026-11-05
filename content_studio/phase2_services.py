"""Phase 2 tenant-safe services for the existing Creative Studio."""
from __future__ import annotations

from copy import deepcopy
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps, UnidentifiedImageError

from .dynamic_fields import build_dynamic_context, customer_queryset, dynamic_catalog, product_queryset
from .models import BrandKit, DesignElement, DesignProject, StudioMediaAsset

MAX_IMAGE_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_VIDEO_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_AUDIO_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_MEDIA_PIXELS = 20_000_000
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".webm"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a"}


def parse_tags(value) -> list[str]:
    if isinstance(value, list):
        values = value
    else:
        values = str(value or "").split(",")
    seen, cleaned = set(), []
    for item in values:
        tag = str(item).strip().lower()[:50]
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
    return cleaned[:20]


def validate_media_upload(upload, requested_type: str = "") -> tuple[str, dict]:
    """Validate content by extension, declared MIME and decoded image data."""
    if not upload or not getattr(upload, "name", ""):
        raise ValueError("Select a media file first.")
    extension = Path(upload.name).suffix.lower()
    content_type = str(getattr(upload, "content_type", "") or "").lower()
    size = int(getattr(upload, "size", 0) or 0)
    requested_type = str(requested_type or "").lower()
    metadata: dict = {}

    if extension == ".svg" or content_type == "image/svg+xml":
        if extension != ".svg" or size > MAX_IMAGE_UPLOAD_BYTES:
            raise ValueError("SVG files must use the .svg extension and be 10 MB or smaller.")
        raw = upload.read()
        upload.seek(0)
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("SVG files must be valid UTF-8.") from error
        lowered = source.lower()
        forbidden = ("<script", "<foreignobject", "javascript:", " onload=", " onclick=", " onerror=")
        if "<svg" not in lowered or any(value in lowered for value in forbidden):
            raise ValueError("The SVG contains unsupported active content.")
        return StudioMediaAsset.MediaType.SVG, metadata

    if extension in VIDEO_EXTENSIONS:
        allowed_mimes = {"video/mp4", "video/webm", "application/octet-stream"}
        if content_type not in allowed_mimes or size > MAX_VIDEO_UPLOAD_BYTES:
            raise ValueError("Videos must be MP4/WebM, with a valid MIME type, and 50 MB or smaller.")
        return StudioMediaAsset.MediaType.VIDEO, metadata

    if extension in AUDIO_EXTENSIONS:
        allowed_mimes = {"audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/ogg", "audio/mp4", "audio/x-m4a", "application/octet-stream"}
        if content_type not in allowed_mimes or size > MAX_AUDIO_UPLOAD_BYTES:
            raise ValueError("Audio must be MP3, WAV, OGG, or M4A, with a valid MIME type, and 25 MB or smaller.")
        return StudioMediaAsset.MediaType.AUDIO, metadata

    if extension not in IMAGE_EXTENSIONS or size > MAX_IMAGE_UPLOAD_BYTES:
        raise ValueError("Images must be PNG, JPG, WebP, or GIF and 10 MB or smaller.")
    if content_type and not content_type.startswith("image/"):
        raise ValueError("The image MIME type does not match the selected file.")
    try:
        image = Image.open(upload)
        image.verify()
        upload.seek(0)
        image = Image.open(upload)
        width, height = image.size
        upload.seek(0)
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ValueError("Upload a valid image file.") from error
    if width < 1 or height < 1 or width * height > MAX_MEDIA_PIXELS:
        raise ValueError("Image dimensions are too large for the Studio.")
    metadata.update({"width": width, "height": height})
    media_type = requested_type if requested_type in {"logo", "sticker", "icon"} else StudioMediaAsset.MediaType.IMAGE
    return media_type, metadata


def generate_thumbnail(asset: StudioMediaAsset) -> None:
    """Create a small stored thumbnail for raster images, without remote fetching."""
    if asset.media_type not in {"image", "logo", "sticker", "icon"} or not asset.file:
        return
    try:
        with asset.file.open("rb") as source:
            image = Image.open(source)
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((480, 480), Image.Resampling.LANCZOS)
            background = Image.new("RGBA", image.size, "#ffffff")
            background.alpha_composite(image)
            output = BytesIO()
            background.convert("RGB").save(output, format="JPEG", quality=85, optimize=True)
        asset.thumbnail.save(f"{Path(asset.name).stem[:80] or 'media'}-thumb.jpg", ContentFile(output.getvalue()), save=False)
        asset.save(update_fields=["thumbnail", "updated_at"])
    except (OSError, ValueError, UnidentifiedImageError):
        # A thumbnail failure must not discard a valid original upload.
        return


def media_asset_payload(asset: StudioMediaAsset) -> dict:
    return {
        "id": asset.pk,
        "name": asset.name,
        "url": asset.file.url if asset.file else "",
        "thumbnail_url": asset.thumbnail.url if asset.thumbnail else (asset.file.url if asset.file else ""),
        "media_type": asset.media_type,
        "category": asset.category,
        "tags": asset.tags if isinstance(asset.tags, list) else [],
        "is_favorite": asset.is_favorite,
        "content_type": asset.content_type,
        "file_size": asset.file_size,
        "metadata": asset.metadata if isinstance(asset.metadata, dict) else {},
        "created_at": asset.created_at.isoformat(),
        "updated_at": asset.updated_at.isoformat() if asset.updated_at else None,
    }


def apply_brand_kit(*, project: DesignProject, brand_kit: BrandKit) -> dict:
    """Attach a same-owner kit and apply only explicit brand-aware element fields."""
    if project.owner_id != brand_kit.owner_id:
        raise PermissionError("A brand kit can only be applied to its owner’s design.")
    with transaction.atomic():
        project.brand_kit = brand_kit
        metadata = deepcopy(project.metadata or {})
        metadata["brand_kit_id"] = brand_kit.pk
        project.metadata = metadata
        project.save(update_fields=["brand_kit", "metadata", "updated_at"])
        for element in project.elements.all():
            style = deepcopy(element.style or {})
            changed = False
            if element.element_type == "text":
                if style.get("use_brand_font") or not style.get("font_family"):
                    style["font_family"] = brand_kit.font_family
                    changed = True
                role = style.get("brand_color")
                if role in {"primary", "secondary", "accent"}:
                    style["color"] = getattr(brand_kit, f"{role}_color")
                    changed = True
            if element.element_type in {"image", "sticker"} and style.get("brand_logo") and brand_kit.logo:
                element.content = brand_kit.logo.url
                changed = True
            if changed:
                element.style = style
                element.save(update_fields=["content", "style"])
    return {
        "project_id": project.pk,
        "brand_kit": {"id": brand_kit.pk, "name": brand_kit.name, "primary_color": brand_kit.primary_color, "secondary_color": brand_kit.secondary_color, "accent_color": brand_kit.accent_color, "font_family": brand_kit.font_family},
        "dynamic_context": build_dynamic_context(project.owner, project),
    }


def set_dynamic_source(*, project: DesignProject, data: dict) -> dict:
    source = data if isinstance(data, dict) else {}
    metadata = deepcopy(project.metadata or {})
    dynamic = metadata.get("dynamic_source") if isinstance(metadata.get("dynamic_source"), dict) else {}
    product_id = source.get("product_id")
    customer_id = source.get("customer_id")
    if product_id not in (None, ""):
        product = product_queryset(project.owner).filter(pk=product_id).first()
        if not product:
            raise ValueError("The selected product is not available to this tenant.")
        dynamic["product_id"] = product.pk
    elif source.get("clear_product"):
        dynamic.pop("product_id", None)
    if customer_id not in (None, ""):
        customer = customer_queryset(project.owner).filter(pk=customer_id).first()
        if not customer:
            raise ValueError("The selected customer is not available to this tenant.")
        dynamic["customer_id"] = customer.pk
    elif source.get("clear_customer"):
        dynamic.pop("customer_id", None)
    for key in ("sale_price", "offer"):
        if key in source:
            dynamic[key] = str(source[key])[:200]
    metadata["dynamic_source"] = dynamic
    project.metadata = metadata
    project.save(update_fields=["metadata", "updated_at"])
    return dynamic_catalog(project.owner, project)
