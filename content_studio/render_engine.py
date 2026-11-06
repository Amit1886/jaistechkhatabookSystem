from __future__ import annotations

from io import BytesIO
import logging
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.conf import settings
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from .qr_generator import generate_qr

logger = logging.getLogger(__name__)
MAX_RENDER_PIXELS = 20_000_000
SUPPORTED_EXPORT_FORMATS = {"png": ("PNG", "image/png"), "jpg": ("JPEG", "image/jpeg"), "jpeg": ("JPEG", "image/jpeg"), "webp": ("WEBP", "image/webp")}


class RenderError(ValueError):
    """Raised when a saved Studio scene cannot be rendered safely."""


def _integer(value, default: int) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _colour(value, default: str) -> str:
    try:
        ImageColor.getrgb(str(value))
        return str(value)
    except (TypeError, ValueError):
        return default


def _font(style: dict):
    size = max(8, min(_integer(style.get("font_size"), 32), 512))
    requested = str(style.get("font_family") or "").strip()
    candidates = [requested, "arial.ttf", "DejaVuSans.ttf"] if requested else ["arial.ttf", "DejaVuSans.ttf"]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def _media_file(value: str) -> Path | None:
    """Resolve only a local MEDIA_URL reference; never fetch a remote URL for an export."""
    if not value:
        return None
    path = unquote(urlparse(str(value)).path).replace("\\", "/")
    media_url = str(getattr(settings, "MEDIA_URL", "/media/") or "/media/").replace("\\", "/")
    if not media_url.startswith("/"):
        media_url = "/" + media_url
    if not media_url.endswith("/"):
        media_url += "/"
    if not path.startswith(media_url):
        return None
    media_root = Path(settings.MEDIA_ROOT).resolve()
    candidate = (media_root / path[len(media_url):].lstrip("/")).resolve()
    if media_root not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def _apply_opacity(layer: Image.Image, opacity) -> Image.Image:
    try:
        opacity = max(0.0, min(float(opacity), 1.0))
    except (TypeError, ValueError):
        opacity = 1.0
    if opacity < 1:
        alpha = layer.getchannel("A").point(lambda value: int(value * opacity))
        layer.putalpha(alpha)
    return layer


def _open_fitted_image(source: Path, width: int, height: int, style: dict) -> Image.Image | None:
    try:
        with Image.open(source) as image:
            source_image = ImageOps.exif_transpose(image).convert("RGBA")
            crop = style.get("crop") if isinstance(style.get("crop"), dict) else {}
            centering = (
                max(0.0, min(float(crop.get("x", 0.5)), 1.0)),
                max(0.0, min(float(crop.get("y", 0.5)), 1.0)),
            )
            return ImageOps.fit(source_image, (width, height), Image.Resampling.LANCZOS, centering=centering)
    except (OSError, ValueError) as error:
        logger.warning("Studio export skipped unreadable media %s: %s", source, error)
        return None


def _draw_text(layer: Image.Image, element: dict, style: dict) -> None:
    draw = ImageDraw.Draw(layer)
    width, height = layer.size
    text = str(element.get("content") or "")
    font = _font(style)
    align = str(style.get("text_align", "left")).lower()
    align = align if align in {"left", "center", "right"} else "left"
    anchor_x = {"center": width // 2, "right": width - 1}.get(align, 0)
    anchor = {"center": "mm", "right": "rm"}.get(align, "lm")
    fill = _colour(style.get("color", "#111827"), "#111827")
    background = style.get("background_color")
    if background:
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=max(0, _integer(style.get("background_radius"), 0)), fill=_colour(background, "#FFFFFF"))
    shadow = style.get("shadow") if isinstance(style.get("shadow"), dict) else {}
    if shadow.get("color"):
        draw.multiline_text((anchor_x + _integer(shadow.get("x"), 2), height // 2 + _integer(shadow.get("y"), 2)), text, fill=_colour(shadow["color"], "#64748B"), font=font, anchor=anchor, align=align, spacing=max(1, _integer(style.get("line_height"), 4)))
    draw.multiline_text(
        (anchor_x, height // 2), text, fill=fill, font=font, anchor=anchor, align=align,
        spacing=max(1, _integer(style.get("line_height"), 4)),
        stroke_width=max(0, _integer(style.get("outline_width"), 0)),
        stroke_fill=_colour(style.get("outline_color", fill), fill),
    )
    if style.get("underline"):
        bbox = draw.multiline_textbbox((anchor_x, height // 2), text, font=font, anchor=anchor, align=align)
        draw.line((bbox[0], bbox[3] + 2, bbox[2], bbox[3] + 2), fill=fill, width=max(1, _integer(style.get("underline_width"), 2)))


def _element_layer(element: dict) -> Image.Image | None:
    width = max(1, _integer(element.get("width"), 100))
    height = max(1, _integer(element.get("height"), 100))
    element_type = str(element.get("type", element.get("element_type", ""))).lower()
    style = element.get("style") if isinstance(element.get("style"), dict) else {}
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    if element_type == "shape":
        fill = _colour(style.get("fill", style.get("background_color", "#111827")), "#111827")
        stroke = _colour(style.get("stroke", fill), fill)
        stroke_width = max(0, _integer(style.get("stroke_width"), 0))
        shape = str(style.get("shape", "rectangle")).lower()
        if shape in {"circle", "ellipse"}:
            draw.ellipse((0, 0, width - 1, height - 1), fill=fill, outline=stroke if stroke_width else None, width=stroke_width)
        elif shape in {"rounded", "rounded_rectangle"}:
            radius = min(width, height, max(0, _integer(style.get("border_radius", style.get("radius", 16)), 16)))
            draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=fill, outline=stroke if stroke_width else None, width=stroke_width)
        else:
            draw.rectangle((0, 0, width - 1, height - 1), fill=fill, outline=stroke if stroke_width else None, width=stroke_width)
    elif element_type == "line":
        draw.line((0, height // 2, width, height // 2), fill=_colour(style.get("color", style.get("stroke", "#111827")), "#111827"), width=max(1, _integer(style.get("stroke_width"), 3)))
    elif element_type == "frame":
        stroke_width = max(1, _integer(style.get("stroke_width"), 4))
        draw.rounded_rectangle((stroke_width // 2, stroke_width // 2, width - 1 - stroke_width // 2, height - 1 - stroke_width // 2), radius=max(0, _integer(style.get("border_radius"), 0)), outline=_colour(style.get("stroke", "#111827"), "#111827"), width=stroke_width)
    elif element_type == "text":
        _draw_text(layer, element, style)
    elif element_type in {"image", "sticker"}:
        source = _media_file(str(element.get("content") or style.get("url") or ""))
        if not source:
            return None
        fitted = _open_fitted_image(source, width, height, style)
        if fitted is None:
            return None
        layer.alpha_composite(fitted)
    elif element_type == "qr":
        try:
            payload = str(element.get("content") or style.get("data") or "https://jaistech.local")
            qr = Image.open(BytesIO(generate_qr(payload, max(width, height)))).convert("RGBA")
            layer.alpha_composite(ImageOps.fit(qr, (width, height), Image.Resampling.NEAREST))
        except (ValueError, OSError) as error:
            logger.warning("Studio export skipped QR element: %s", error)
            return None
    elif element_type == "video":
        poster = _media_file(str(style.get("poster") or ""))
        if poster:
            fitted = _open_fitted_image(poster, width, height, style)
            if fitted is not None:
                layer.alpha_composite(fitted)
        else:
            draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=12, fill="#0F172A")
            draw.polygon(((width * 0.42, height * 0.30), (width * 0.42, height * 0.70), (width * 0.70, height * 0.50)), fill="#FFFFFF")
    else:
        return None

    layer = _apply_opacity(layer, element.get("opacity", 1))
    rotation = _integer(element.get("rotation"), 0) % 360
    return layer.rotate(-rotation, expand=True, resample=Image.Resampling.BICUBIC) if rotation else layer


def render_design(project_data: dict, image_format: str = "PNG") -> bytes:
    """Render a current saved scene as an actual PNG, JPG, or WebP file."""
    if not isinstance(project_data, dict):
        raise RenderError("A Studio scene is required for export.")
    normalized = str(image_format or "PNG").lower()
    if normalized == "jpeg":
        normalized = "jpg"
    if normalized not in SUPPORTED_EXPORT_FORMATS:
        raise RenderError("Supported export formats are PNG, JPG, and WebP.")
    width = _integer(project_data.get("width"), 1080)
    height = _integer(project_data.get("height"), 1080)
    if width < 1 or height < 1 or width * height > MAX_RENDER_PIXELS:
        raise RenderError("Canvas dimensions are too large to export safely.")
    canvas = Image.new("RGBA", (width, height), _colour(project_data.get("background_color"), "#FFFFFF"))
    elements = project_data.get("elements") if isinstance(project_data.get("elements"), list) else []
    for element in sorted((item for item in elements if isinstance(item, dict)), key=lambda item: _integer(item.get("z_index"), 0)):
        if element.get("style", {}).get("hidden"):
            continue
        layer = _element_layer(element)
        if layer is None:
            continue
        x = _integer(element.get("x"), 0)
        y = _integer(element.get("y"), 0)
        if _integer(element.get("rotation"), 0) % 360:
            x -= (layer.width - max(1, _integer(element.get("width"), 100))) // 2
            y -= (layer.height - max(1, _integer(element.get("height"), 100))) // 2
        canvas.alpha_composite(layer, (x, y))
    output = BytesIO()
    pillow_format, _ = SUPPORTED_EXPORT_FORMATS[normalized]
    if pillow_format == "JPEG":
        canvas.convert("RGB").save(output, format=pillow_format, quality=95, optimize=True)
    elif pillow_format == "WEBP":
        canvas.save(output, format=pillow_format, quality=95, method=6)
    else:
        canvas.save(output, format=pillow_format, optimize=True)
    return output.getvalue()


def render_project(project) -> dict:
    """Build a structured scene dict from a DesignProject and its ordered elements."""
    from .models import DesignElement
    elements = [{"id": element.pk, "type": element.element_type, "x": element.x, "y": element.y, "width": element.width, "height": element.height, "rotation": element.rotation, "opacity": element.opacity, "content": element.content, "style": element.style or {}, "z_index": element.z_index} for element in DesignElement.objects.filter(project=project)]
    brand_kit = None
    if getattr(project, "brand_kit", None):
        brand_kit = {"primary_color": project.brand_kit.primary_color, "secondary_color": project.brand_kit.secondary_color, "font_family": project.brand_kit.font_family}
    return {"title": project.title, "width": project.width, "height": project.height, "background_color": project.background_color, "brand_kit": brand_kit, "pages": [{"id": page.pk, "name": page.name, "width": page.width, "height": page.height, "order": page.order} for page in project.pages.all()], "elements": elements}