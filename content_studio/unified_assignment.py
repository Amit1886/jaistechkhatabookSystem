"""
Unified Document & Channel Assignment Service (Phase J18-C2).

Provides one consistent backend assignment interface for all 14 supported
ERP document and business channel targets while reusing existing storage:
- Document targets -> PrintTemplate.design_project
- Channel targets -> content_studio.channel_runtime
  (ecommerce is an explicit compatibility alias for storefront)
"""
from __future__ import annotations

from typing import Any
from django.db import transaction

from content_studio.models import DesignProject
from content_studio.channel_runtime import (
    assign_channel_screen_design,
    unassign_channel_screen_design,
    resolve_channel_screen_design,
    _run_with_sqlite_lock_retry,
)
from printer_config.models import PrintTemplate

DOCUMENT_TARGETS = (
    "invoice",
    "quotation",
    "sales_order",
    "customer_payment_receipt",
    "supplier_payment_receipt",
    "purchase_order",
    "credit_note",
    "debit_note",
    "delivery_challan",
    "transport_receipt",
)

CHANNEL_TARGETS = (
    "pos",
    "selfcheckout",
    "storefront",
    "ecommerce",  # Compatibility alias for storefront
)

ALL_ASSIGNMENT_TARGETS = DOCUMENT_TARGETS + CHANNEL_TARGETS


def _normalize_target(target: str) -> tuple[str, str, str]:
    """Return (raw_target, target_type, effective_target)."""
    raw = (target or "").strip().lower()
    if raw in DOCUMENT_TARGETS:
        return raw, "document", raw
    if raw in CHANNEL_TARGETS:
        effective = "storefront" if raw == "ecommerce" else raw
        return raw, "channel", effective
    raise ValueError(f"Unsupported assignment target: '{target}'.")


def _require_authenticated(user) -> None:
    if not user or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication is required for assignment operations.")


def _can_access_project(user, project: DesignProject) -> bool:
    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return True
    if project.owner_id == getattr(user, "id", None):
        return True
    if getattr(project, "is_public", False):
        return True
    return False


def validate_assignment_target(target: str, user=None) -> dict[str, Any]:
    _require_authenticated(user)
    raw, target_type, effective = _normalize_target(target)
    return {
        "success": True,
        "target": raw,
        "target_type": target_type,
        "effective_target": effective,
    }


def get_assignment_status(target: str, user=None) -> dict[str, Any]:
    _require_authenticated(user)
    raw, target_type, effective = _normalize_target(target)

    if target_type == "channel":
        resolved = resolve_channel_screen_design(effective, user=user)
        proj = resolved.get("project") if isinstance(resolved, dict) else None
        proj_id = (
            proj.get("id")
            if isinstance(proj, dict)
            else getattr(proj, "id", None)
        )
        return {
            "success": True,
            "target": raw,
            "target_type": "channel",
            "effective_target": effective,
            "assigned_project_id": proj_id,
            "status": "assigned" if proj_id else "unassigned",
            "error": None,
        }

    # Document target -> PrintTemplate.design_project
    qs = PrintTemplate.objects.filter(document_type=effective, is_active=True).order_by("-is_default", "id")
    pt = qs.first()
    conflict = qs.filter(design_project__isnull=False).count() > 1
    proj_id = pt.design_project_id if pt else None
    return {
        "success": True,
        "target": raw,
        "target_type": "document",
        "effective_target": effective,
        "assigned_project_id": proj_id,
        "print_template_id": pt.id if pt else None,
        "status": "assigned" if proj_id else ("no_print_template" if not pt else "unassigned"),
        "conflict": conflict,
        "error": None,
    }


def assign_design_to_target(target: str, design_project_id: int, user=None) -> dict[str, Any]:
    def _op():
        with transaction.atomic():
            return _assign_design_to_target_tx(target, design_project_id, user=user)
    return _run_with_sqlite_lock_retry(_op)


def _assign_design_to_target_tx(target: str, design_project_id: int, user=None) -> dict[str, Any]:
    _require_authenticated(user)
    raw, target_type, effective = _normalize_target(target)

    project = DesignProject.objects.filter(id=design_project_id).first()
    if not project:
        return {
            "success": False,
            "target": raw,
            "target_type": target_type,
            "assigned_project_id": None,
            "previous_assignment_id": None,
            "status": "error",
            "error": f"DesignProject {design_project_id} does not exist.",
        }

    if hasattr(project, "is_active") and not project.is_active:
        return {
            "success": False,
            "target": raw,
            "target_type": target_type,
            "assigned_project_id": None,
            "previous_assignment_id": None,
            "status": "error",
            "error": f"DesignProject {design_project_id} is inactive.",
        }

    if not _can_access_project(user, project):
        raise PermissionError("You do not have permission to assign this DesignProject.")

    if target_type == "channel":
        if project.owner_id != getattr(user, "id", None):
            raise PermissionError("Only the project owner may assign a channel screen design.")
        prev = get_assignment_status(raw, user=user).get("assigned_project_id")
        assign_channel_screen_design(effective, project.id, user)
        return {
            "success": True,
            "target": raw,
            "target_type": "channel",
            "assigned_project_id": project.id,
            "previous_assignment_id": prev,
            "status": "assigned",
            "error": None,
        }

    # Document target -> PrintTemplate.design_project (do not silently create PrintTemplate rows)
    pt = PrintTemplate.objects.filter(document_type=effective, is_active=True).order_by("-is_default", "id").first()
    if not pt:
        return {
            "success": False,
            "target": raw,
            "target_type": "document",
            "assigned_project_id": None,
            "previous_assignment_id": None,
            "status": "no_print_template",
            "error": f"No active PrintTemplate found for document type '{effective}'.",
        }

    prev = pt.design_project_id
    pt.design_project = project
    pt.save(update_fields=["design_project"])
    return {
        "success": True,
        "target": raw,
        "target_type": "document",
        "assigned_project_id": project.id,
        "previous_assignment_id": prev,
        "status": "assigned",
        "error": None,
    }


def unassign_design_from_target(target: str, user=None) -> dict[str, Any]:
    def _op():
        with transaction.atomic():
            return _unassign_design_from_target_tx(target, user=user)
    return _run_with_sqlite_lock_retry(_op)


def _unassign_design_from_target_tx(target: str, user=None) -> dict[str, Any]:
    _require_authenticated(user)
    raw, target_type, effective = _normalize_target(target)

    if target_type == "channel":
        prev = get_assignment_status(raw, user=user).get("assigned_project_id")
        if prev:
            unassign_channel_screen_design(effective, prev, user)
        return {
            "success": True,
            "target": raw,
            "target_type": "channel",
            "assigned_project_id": None,
            "previous_assignment_id": prev,
            "status": "unassigned",
            "error": None,
        }

    pt = PrintTemplate.objects.filter(document_type=effective, is_active=True).order_by("-is_default", "id").first()
    if not pt:
        return {
            "success": False,
            "target": raw,
            "target_type": "document",
            "assigned_project_id": None,
            "previous_assignment_id": None,
            "status": "no_print_template",
            "error": f"No active PrintTemplate found for document type '{effective}'.",
        }

    prev = pt.design_project_id
    pt.design_project = None
    pt.save(update_fields=["design_project"])
    return {
        "success": True,
        "target": raw,
        "target_type": "document",
        "assigned_project_id": None,
        "previous_assignment_id": prev,
        "status": "unassigned",
        "error": None,
    }
