"""Unified, tenant-aware DesignProject screen-assignment & runtime resolver."""

from __future__ import annotations

from typing import Any

CHANNEL_CATEGORY_PREFIXES: dict[str, str] = {
    "pos": "pos-",
    "selfcheckout": "sc-",
    "storefront": "ecom-",
}


def _resolve_owner_ids(user=None, tenant=None, store=None, kiosk=None) -> list[int]:
    """Resolve authorized owner user IDs from trusted server-side tenant/store/user context."""
    owner_ids: list[int] = []
    for obj in (tenant, store, kiosk):
        if obj is None:
            continue
        for attr in ("owner_id", "user_id"):
            val = getattr(obj, attr, None)
            if val and val not in owner_ids:
                owner_ids.append(val)
    if user is not None and getattr(user, "is_authenticated", False):
        if user.id not in owner_ids:
            owner_ids.append(user.id)
        try:
            for mem in user.tenant_memberships.select_related("tenant").all():
                t_owner = getattr(mem.tenant, "owner_id", None)
                if t_owner and t_owner not in owner_ids:
                    owner_ids.append(t_owner)
        except Exception:
            pass
    return owner_ids


def serialize_project_scene(project) -> dict[str, Any]:
    """Serialize a DesignProject and its DesignElements into a safe renderable config."""
    elements = [
        {
            "id": str(el.id),
            "element_type": el.element_type,
            "x": el.x,
            "y": el.y,
            "width": el.width,
            "height": el.height,
            "z_index": el.z_index,
            "rotation": getattr(el, "rotation", 0),
            "opacity": getattr(el, "opacity", 1.0),
            "content": el.content,
            "style": el.style or {},
        }
        for el in project.elements.all().order_by("z_index", "id")
    ]
    return {
        "project": {
            "id": project.id,
            "title": project.title,
            "width": project.width,
            "height": project.height,
            "background_color": project.background_color,
        },
        "elements": elements,
    }


def resolve_channel_screen_design(
    channel: str,
    user=None,
    tenant=None,
    store=None,
    kiosk=None,
) -> dict[str, Any] | None:
    """Resolve the active DesignProject screen assignment for the given channel and trusted context."""
    if channel not in CHANNEL_CATEGORY_PREFIXES:
        return None
    owner_ids = _resolve_owner_ids(user=user, tenant=tenant, store=store, kiosk=kiosk)
    if not owner_ids:
        return None
    from content_studio.models import DesignProject

    project = (
        DesignProject.objects.filter(
            owner_id__in=owner_ids,
            metadata__channel_assignment=channel,
        )
        .exclude(status="archived")
        .prefetch_related("elements")
        .order_by("-updated_at")
        .first()
    )
    if project is None:
        return None
    return serialize_project_scene(project)


def _run_with_sqlite_lock_retry(fn, max_retries: int = 4, base_delay: float = 0.05):
    import time
    from django.db import connection, OperationalError

    for attempt in range(max_retries + 1):
        try:
            return fn()
        except OperationalError as exc:
            msg = str(exc).lower()
            if connection.vendor != "sqlite" or ("locked" not in msg and "busy" not in msg) or attempt >= max_retries:
                raise
            time.sleep(base_delay * (2 ** attempt))


def assign_channel_screen_design(channel: str, project_id: int, user) -> Any:
    """Assign a user-owned DesignProject to a channel screen, preserving unrelated metadata."""
    if channel not in CHANNEL_CATEGORY_PREFIXES:
        raise ValueError(f"Unsupported channel: {channel}")
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required")
    from django.db import transaction
    from content_studio.models import DesignProject

    with transaction.atomic():
        project = DesignProject.objects.get(pk=project_id, owner=user)
        for stale in DesignProject.objects.filter(
            owner=user, metadata__channel_assignment=channel
        ).exclude(pk=project.pk):
            stale_meta = dict(stale.metadata or {})
            stale_meta.pop("channel_assignment", None)
            stale.metadata = stale_meta
            stale.save(update_fields=["metadata", "updated_at"])

        meta = dict(project.metadata or {})
        meta["channel_assignment"] = channel
        project.metadata = meta
        project.save(update_fields=["metadata", "updated_at"])
        return project


def unassign_channel_screen_design(channel: str, project_id: int, user) -> Any:
    """Remove channel assignment from a user-owned DesignProject, preserving unrelated metadata."""
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication required")
    from django.db import transaction
    from content_studio.models import DesignProject

    with transaction.atomic():
        project = DesignProject.objects.get(pk=project_id, owner=user)
        for p in DesignProject.objects.filter(owner=user, metadata__channel_assignment=channel):
            p_meta = dict(p.metadata or {})
            p_meta.pop("channel_assignment", None)
            p.metadata = p_meta
            p.save(update_fields=["metadata", "updated_at"])
        return project
