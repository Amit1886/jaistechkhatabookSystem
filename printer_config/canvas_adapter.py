from __future__ import annotations

import html
import logging
import os
import re
from decimal import Decimal
from typing import Any

from django.conf import settings

from content_studio.models import DesignElement, DesignPage, DesignProject
from core_settings.pdf_unicode_engine import get_static_font_css

logger = logging.getLogger(__name__)

PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}")

PAPER_DIMENSIONS_MM: dict[str, tuple[float, float]] = {
    "a4": (210.0, 297.0),
    "a5": (148.0, 210.0),
    "letter": (215.9, 279.4),
    "80mm": (80.0, 0.0),
    "58mm": (58.0, 0.0),
}


class CanvasRenderError(Exception):
    """Controlled error raised when a linked DesignProject cannot be rendered."""


def _resolve_context_value(context: dict[str, Any], dotted_key: str) -> Any:
    current: Any = context
    for part in dotted_key.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _safe_media_path(raw_path: str) -> str | None:
    if not raw_path or raw_path.startswith(("http://", "https://", "javascript:", "data:")):
        return None
    media_root = os.path.realpath(str(getattr(settings, "MEDIA_ROOT", "")))
    if not media_root:
        return None
    rel = raw_path.lstrip("/")
    if rel.startswith("media/"):
        rel = rel[len("media/") :]
    candidate = os.path.realpath(os.path.join(media_root, rel))
    if not candidate.startswith(media_root + os.sep) and candidate != media_root:
        return None
    if not os.path.exists(candidate):
        return None
    return candidate


class CanvasToPrintAdapter:
    """
    Converts a linked content_studio.DesignProject (DesignPages + DesignElements)
    into xhtml2pdf-compatible HTML/CSS using PrintTemplate paper dimensions and
    whitelisted ERP document context placeholders.
    """

    def __init__(self, print_template, user_template=None):
        self.print_template = print_template
        self.user_template = user_template
        self.project: DesignProject | None = getattr(print_template, "design_project", None)

    def _get_paper_spec(self, paper_size: str | None = None) -> tuple[str, float, float, bool]:
        raw_paper = (
            paper_size
            or (self.user_template.paper_size if self.user_template else None)
            or self.print_template.paper_size
            or "a4"
        ).lower()
        is_thermal = raw_paper in ("58mm", "80mm") or bool(getattr(self.print_template, "thermal_layout", False))
        if raw_paper in PAPER_DIMENSIONS_MM:
            w_mm, h_mm = PAPER_DIMENSIONS_MM[raw_paper]
            return raw_paper, w_mm, h_mm, is_thermal
        w_val = float(
            (self.user_template.width_value if self.user_template and self.user_template.width_value else None)
            or self.print_template.width_value
            or 210.0
        )
        h_val = float(
            (self.user_template.height_value if self.user_template and self.user_template.height_value else None)
            or self.print_template.height_value
            or 297.4
        )
        return raw_paper, w_val, h_val, is_thermal

    def _substitute_placeholders(self, text: str, context: dict[str, Any]) -> str:
        whitelist = set(self.print_template.placeholder_whitelist or [])

        def _replace(match: re.Match) -> str:
            key = match.group(1)
            if whitelist and key not in whitelist:
                return ""
            val = _resolve_context_value(context, key)
            if val is None:
                return ""
            if isinstance(val, Decimal):
                return html.escape(f"{val:.2f}")
            return html.escape(str(val))

        return PLACEHOLDER_RE.sub(_replace, text or "")

    def _render_items_table(self, context: dict[str, Any]) -> str:
        items = context.get("items") or context.get("line_items") or []
        if not isinstance(items, list) or not items:
            return "<p style='font-size:10px;color:#666;'>No line items</p>"
        rows_html = []
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue
            name = html.escape(str(item.get("name") or item.get("description") or f"Item {idx}"))
            qty = html.escape(str(item.get("qty") or item.get("quantity") or ""))
            rate = html.escape(str(item.get("rate") or item.get("price") or ""))
            amount = html.escape(str(item.get("amount") or item.get("total") or ""))
            rows_html.append(
                f"<tr><td>{idx}</td><td>{name}</td><td style='text-align:right'>{qty}</td>"
                f"<td style='text-align:right'>{rate}</td><td style='text-align:right'>{amount}</td></tr>"
            )
        return (
            "<table style='width:100%;border-collapse:collapse;font-size:10px;'>"
            "<thead><tr><th style='border:1px solid #ccc;padding:3px;'>#</th>"
            "<th style='border:1px solid #ccc;padding:3px;'>Item</th>"
            "<th style='border:1px solid #ccc;padding:3px;text-align:right;'>Qty</th>"
            "<th style='border:1px solid #ccc;padding:3px;text-align:right;'>Rate</th>"
            "<th style='border:1px solid #ccc;padding:3px;text-align:right;'>Amount</th></tr></thead>"
            f"<tbody>{''.join(rows_html)}</tbody></table>"
        )

    def _render_element(
        self,
        el: DesignElement,
        context: dict[str, Any],
        scale_x: float,
        scale_y: float,
        margin_left: float,
        margin_top: float,
    ) -> str:
        el_type = (el.element_type or "text").lower()
        if el_type == "video":
            logger.warning("Skipping unsupported canvas video element %s in print/PDF.", el.id)
            return ""

        style_json = el.style or {}
        if style_json.get("hidden") is True:
            return ""
        x_mm = margin_left + (float(el.x or 0) * scale_x)
        y_mm = margin_top + (float(el.y or 0) * scale_y)
        w_mm = max(1.0, float(el.width or 100) * scale_x)
        h_mm = max(1.0, float(el.height or 20) * scale_y)

        font_size = html.escape(str(style_json.get("fontSize") or style_json.get("font_size") or 12))
        color = html.escape(str(style_json.get("color") or "#111827"))
        bg = html.escape(str(style_json.get("backgroundColor") or style_json.get("background") or "transparent"))
        align = html.escape(str(style_json.get("textAlign") or style_json.get("align") or "left"))
        raw_font_family = style_json.get("fontFamily") or style_json.get("font_family")
        raw_font_weight = style_json.get("fontWeight") or style_json.get("font_weight")

        box_style = (
            f"position:absolute;left:{x_mm:.2f}mm;top:{y_mm:.2f}mm;"
            f"width:{w_mm:.2f}mm;height:{h_mm:.2f}mm;"
            f"color:{color};background:{bg};text-align:{align};font-size:{font_size}px;"
        )
        if raw_font_family:
            clean_font = re.sub(r"[;{}<>\"']", "", str(raw_font_family)).strip()
            if clean_font:
                box_style += f"font-family:{html.escape(clean_font)};"
        if raw_font_weight:
            clean_weight = re.sub(r"[;{}<>\"']", "", str(raw_font_weight)).strip()
            if clean_weight:
                box_style += f"font-weight:{html.escape(clean_weight)};"

        if el_type in ("text", "heading"):
            if "{{items}}" in (el.content or "") or "{{line_items}}" in (el.content or ""):
                return f"<div style='{box_style}'>{self._render_items_table(context)}</div>"
            rendered_text = self._substitute_placeholders(el.content or "", context)
            return f"<div style='{box_style}'>{rendered_text}</div>"

        if el_type in ("image", "sticker", "frame"):
            safe_path = _safe_media_path((el.content or "").strip())
            if not safe_path:
                return ""
            return f"<div style='{box_style}'><img src='file://{html.escape(safe_path)}' style='width:100%;height:100%;object-fit:contain;'/></div>"

        if el_type in ("shape", "line"):
            border = html.escape(str(style_json.get("border") or "1px solid #d1d5db"))
            return f"<div style='{box_style}border:{border};'></div>"

        if el_type == "qr":
            qr_mode = str(style_json.get("qr_mode") or "dynamic_upi").strip().lower()
            raw_val = (el.content or "").strip()
            if qr_mode == "invoice_reference":
                val = str((context.get("document") or {}).get("number") or context.get("barcode_value") or raw_val).strip()
            elif qr_mode == "static_upi":
                upi = str(style_json.get("upi_id") or (context.get("metadata") or {}).get("upi_id") or "").strip()
                if upi:
                    from urllib.parse import urlencode
                    val = f"upi://pay?{urlencode({'pa': upi, 'cu': 'INR'})}"
                else:
                    val = str((context.get("document") or {}).get("number") or raw_val).strip()
            else:
                val = self._substitute_placeholders(raw_val, context).strip()
                if not val or val == raw_val:
                    val = str(context.get("qr_value") or "").strip()
            if val:
                try:
                    from printer_config.services.template_renderer import _generate_qr_data_uri

                    data_uri = _generate_qr_data_uri(val)
                    if data_uri:
                        label = "Scan &amp; Pay (UPI)" if val.startswith("upi://") else ""
                        label_html = (
                            f"<div style='font-size:7px;text-align:center;color:#374151;margin-top:2px;'>{label}</div>"
                            if label
                            else ""
                        )
                        return (
                            f"<div style='{box_style}text-align:center;'>"
                            f"<img src='{data_uri}' alt='QR' style='width:100%;height:auto;max-height:100%;object-fit:contain;display:block;margin:0 auto;' />"
                            f"{label_html}</div>"
                        )
                except Exception:
                    pass
            return f"<div style='{box_style}border:1px dashed #9ca3af;padding:2px;font-size:9px;'>[QR: {html.escape(val)}]</div>"

        if el_type in ("barcode", "icon", "svg"):
            val = self._substitute_placeholders(el.content or "", context)
            return f"<div style='{box_style}border:1px dashed #9ca3af;padding:2px;font-size:9px;'>[{el_type.upper()}: {val}]</div>"

        return ""

    def render_html(
        self,
        context: dict[str, Any],
        *,
        paper_size: str | None = None,
        for_browser: bool = False,
    ) -> tuple[str, str]:
        if not self.project:
            raise CanvasRenderError("No DesignProject is linked to this PrintTemplate.")

        pages = list(DesignPage.objects.filter(project=self.project).order_by("order", "id"))
        elements = list(DesignElement.objects.filter(project=self.project).order_by("z_index", "created_at"))
        if not pages and not elements:
            raise CanvasRenderError(f"Linked DesignProject '{self.project.title}' has no pages or elements.")

        if not pages:
            pages = [
                DesignPage(
                    project=self.project,
                    name="Page 1",
                    width=self.project.width or 1080,
                    height=self.project.height or 1080,
                    order=0,
                )
            ]

        raw_paper, w_mm, h_mm, is_thermal = self._get_paper_spec(paper_size)
        m_top = float(self.user_template.margin_top if self.user_template else self.print_template.margin_top or 5)
        m_left = float(self.user_template.margin_left if self.user_template else self.print_template.margin_left or 5)
        m_right = float(self.user_template.margin_right if self.user_template else self.print_template.margin_right or 5)
        m_bottom = float(self.user_template.margin_bottom if self.user_template else self.print_template.margin_bottom or 5)

        printable_w = max(10.0, w_mm - m_left - m_right)
        printable_h = max(10.0, (h_mm if h_mm > 0 else 200.0) - m_top - m_bottom)

        page_blocks: list[str] = []
        computed_thermal_h: float = 0.0
        for idx, page in enumerate(pages):
            cw = float(page.width or self.project.width or 1080)
            ch = float(page.height or self.project.height or 1080)
            if is_thermal:
                scale_x = printable_w / cw
                scale_y = scale_x
            else:
                scale = min(printable_w / cw, printable_h / ch)
                scale_x = scale
                scale_y = scale

            el_html = "".join(
                self._render_element(el, context, scale_x, scale_y, m_left, m_top)
                for el in elements
            )
            if is_thermal:
                el_bottom_mm = max(
                    (m_top + (float(el.y or 0) + float(el.height or 0)) * scale_y for el in elements),
                    default=0.0,
                )
                page_bottom_mm = el_bottom_mm + m_bottom + 8.0
                computed_thermal_h = max(computed_thermal_h, page_bottom_mm)
            page_break = "page-break-after:always;" if (idx < len(pages) - 1 and not is_thermal) else ""
            height_css = f"height:{h_mm:.2f}mm;" if not is_thermal else f"min-height:{max(80.0, min(500.0, computed_thermal_h)):.2f}mm;"
            page_blocks.append(
                f"<div class='canvas-page' style='position:relative;width:{w_mm:.2f}mm;{height_css}{page_break}'>{el_html}</div>"
            )

        font_css = get_static_font_css(for_browser=for_browser)
        thermal_h_mm = h_mm if h_mm > 0 else max(80.0, min(500.0, computed_thermal_h))
        page_size_css = f"{w_mm:.2f}mm {thermal_h_mm:.2f}mm" if is_thermal else f"{w_mm:.2f}mm {h_mm:.2f}mm"
        css = f"@page {{ size: {page_size_css}; margin: 0; }}\n{font_css}\nbody {{ margin: 0; padding: 0; }}"
        full_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(page_blocks)}</body></html>"
        return full_html, css
