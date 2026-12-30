from __future__ import annotations

import json
import os
import re

from django.core.exceptions import ValidationError
from django.db import transaction

from content_studio.models import DesignElement, DesignPage, DesignProject, StudioMediaAsset

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
UNSAFE_SVG_RE = re.compile(r"(<script|on[a-z]+\s*=|javascript:|<foreignObject)", re.IGNORECASE)


def upload_studio_asset(*, user, uploaded_file, title: str = "") -> StudioMediaAsset:
    name = os.path.basename(getattr(uploaded_file, "name", "") or "")
    ext = os.path.splitext(name)[1].lower()
    if ext in (".html", ".htm", ".pdf"):
        raise ValidationError("HTML and PDF files cannot be automatically converted into editable canvas designs.")
    if ext not in (".png", ".jpg", ".jpeg", ".svg"):
        raise ValidationError(f"Unsupported file format '{ext}'. Allowed: PNG, JPEG, SVG, or Design JSON.")

    size = getattr(uploaded_file, "size", 0) or 0
    if size <= 0 or size > MAX_UPLOAD_BYTES:
        raise ValidationError("File size must be between 1 byte and 5 MB.")

    raw = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    if ext == ".png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValidationError("Invalid PNG file header.")
    if ext in (".jpg", ".jpeg") and not raw.startswith(b"\xff\xd8\xff"):
        raise ValidationError("Invalid JPEG file header.")
    if ext == ".svg":
        text = raw.decode("utf-8", errors="ignore")
        if "<svg" not in text.lower():
            raise ValidationError("Invalid SVG content.")
        if UNSAFE_SVG_RE.search(text):
            raise ValidationError("SVG contains unsafe scripts, event handlers, or external references.")

    return StudioMediaAsset.objects.create(
        owner=user,
        media_type=StudioMediaAsset.MediaType.IMAGE,
        file=uploaded_file,
    )


@transaction.atomic
def import_design_json(*, user, raw_json: str | bytes, title: str = "Imported Design") -> DesignProject:
    try:
        data = json.loads(raw_json.decode("utf-8") if isinstance(raw_json, bytes) else raw_json)
    except Exception as exc:
        raise ValidationError("Invalid JSON file.") from exc

    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise ValidationError("Design JSON must be an object containing an 'elements' list.")

    width = int(data.get("width") or 794)
    height = int(data.get("height") or 1123)
    project = DesignProject.objects.create(
        owner=user,
        title=(data.get("title") or title)[:200],
        width=width,
        height=height,
        status="draft",
    )
    DesignPage.objects.create(project=project, name="Page 1", width=width, height=height, order=0)

    valid_types = {c[0] for c in DesignElement.ELEMENT_TYPES}
    for idx, el in enumerate(data["elements"]):
        if not isinstance(el, dict):
            raise ValidationError("Each element in 'elements' must be a JSON object.")
        el_type = str(el.get("element_type") or "text").lower()
        if el_type not in valid_types:
            raise ValidationError(f"Unsupported element_type '{el_type}'.")
        DesignElement.objects.create(
            project=project,
            element_type=el_type,
            x=float(el.get("x") or 0),
            y=float(el.get("y") or 0),
            width=float(el.get("width") or 100),
            height=float(el.get("height") or 30),
            content=str(el.get("content") or ""),
            style=el.get("style") if isinstance(el.get("style"), dict) else {},
            z_index=idx,
        )
    return project
