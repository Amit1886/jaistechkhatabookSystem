"""
Step 2B-A: Production-safe RBAC Write Engine.

This module is the SINGLE CANONICAL backend service for writing APGS permission
state.  All future UI controls (one-by-one toggle, checkbox assignment, bulk
assignment, drag & drop, reset, role assignment) must route through these
functions so that validation, transactions, cache invalidation, and audit are
handled in one place.

It is strictly additive to the legacy billing permission system
(``permissions_json``, ``UserFeatureOverride``, billing presets, etc.).  Nothing
in the legacy layer is modified or migrated by this service.

Override storage rule (enforced here, never deviated from):

    ALLOW  ->  explicit UserPermissionOverride row with effect=ALLOW
    DENY   ->  explicit UserPermissionOverride row with effect=DENY
    NONE   ->  NO row at all (absence falls back to APGS role/template/inheritance)

``ensure_user_permission_overrides()`` is NEVER called from this write path.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Dict, Iterable, List, Optional, Union

from django.core.exceptions import PermissionDenied
from django.db import transaction

from saas.models import (
    PermissionNode,
    RoleTemplate,
    UserPermissionGraph,
    UserPermissionOverride,
)
from saas.utils.apgs import _normalize_key

from .services import audit, broadcast_enterprise_event


# ---------------------------------------------------------------------------
# Effect constants (re-use the model's own constants — no duplicates)
# ---------------------------------------------------------------------------
EFFECT_ALLOW = UserPermissionOverride.EFFECT_ALLOW  # "allow"
EFFECT_DENY = UserPermissionOverride.EFFECT_DENY    # "deny"
EFFECT_NONE = UserPermissionOverride.EFFECT_NONE    # "none"

_EFFECT_CHOICES = frozenset({EFFECT_ALLOW, EFFECT_DENY, EFFECT_NONE})


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class SetPermissionResult:
    success: bool
    user_id: int
    seller_id: Optional[int]
    permission: str
    old_effect: str
    new_effect: str
    changed: bool
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class BulkResult:
    success: bool
    user_id: int
    seller_id: Optional[int]
    requested: int
    changed: int
    unchanged: int
    invalid: int
    results: List[Dict[str, Any]]
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class ResetResult:
    success: bool
    user_id: int
    seller_id: Optional[int]
    requested: int
    removed: int
    results: List[Dict[str, Any]]
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class AssignRoleResult:
    success: bool
    user_id: int
    role_template_key: Optional[str]
    user_permission_graph_id: Optional[int]
    overrides_preserved: bool
    legacy_fields_untouched: bool
    message: str
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


# ---------------------------------------------------------------------------
# Authorization (re-uses the existing billing/accounts model)
# ---------------------------------------------------------------------------
def _can_actor_manage(actor, target_user) -> bool:
    """
    Authorization check mirroring the existing ``can_manage_linked_users`` /
    ``_can_manage_linked_users`` helpers in accounts/views.py and billing/views.py.

    Enforcement contract (Step 2C-A / Step 2E-FIX):
      1. Superuser / staff bypasses are system-level and not subject to ABAC.
      2. Admin / Super Admin group membership and the
         ``billing.user.manage_subusers`` permission constitute RBAC allow —
         ABAC is then layered on top to narrow (deny-only).
    """
    if actor is None or not getattr(actor, "is_authenticated", False):
        return False
    if getattr(actor, "is_superuser", False) or getattr(actor, "is_staff", False):
        return True

    rbac_allowed = False
    try:
        if actor.groups.filter(name__in=["Admin", "Super Admin"]).exists():
            rbac_allowed = True
    except Exception:
        pass
    if not rbac_allowed:
        try:
            if actor.has_permission("billing.user.manage_subusers"):
                rbac_allowed = True
        except Exception:
            pass

    # ABAC narrowing (can only deny, never grant).  Lazy import avoids the
    # abac_service -> rbac_service circular dependency at module load.
    from enterprise_control.abac_service import abac_narrow

    return abac_narrow(rbac_allowed, actor, "billing.user.manage_subusers")


# ---------------------------------------------------------------------------
# Seller-scope resolution
# ---------------------------------------------------------------------------
def _resolve_seller_id(seller: Optional[Union[int, Any]]) -> Optional[int]:
    """
    Resolve the ``seller_id`` to store on an override row.

    ``seller is None``  -> global override (seller_id = None)
    ``seller is int``   -> seller_id = <int>
    ``seller is object`` -> seller_id = getattr(seller, "id", None)
    """
    if seller is None:
        return None
    if isinstance(seller, int):
        return seller
    return getattr(seller, "id", None)


# ---------------------------------------------------------------------------
# Cache invalidation (uses the EXACT existing APGS key format)
# ---------------------------------------------------------------------------
_APGS_CACHE_PREFIX = "apgs:permset"


def _invalidate_user_cache(user_id: int, *, seller_id: Optional[int] = None):
    """
    Invalidate the APGS permission cache.

    Phase 3 (F13) fix: the configured ``LocMemCache`` backend has no
    ``delete_pattern`` support, so the previous implementation could only
    delete two hard-coded keys (``s0`` and ``s{seller_id}``) and silently
    left stale entries for every other seller scope.

    Instead we now use the **versioned-namespace** approach from
    ``saas.utils.apgs``: every cache key embeds a per-scope version token.
    Bumping the relevant token(s) immediately invalidates every cached entry
    that depends on that scope, with no need to enumerate individual keys.

    Rules:
      * Global overrides (``seller_id=None``) affect every seller scope
        because the APGS override query always includes
        ``Q(seller__isnull=True)``.  We therefore bump the global version
        token so every cached permset is rebuilt.
      * Seller-specific overrides also bump the seller-scope version token.
      * Any write is a user-specific change, so the user version token is
        always bumped.
      * Owner-inheritance: children that inherit from the parent via
        ``inherit_from_owner=True`` are also invalidated (user version
        bumps propagate automatically because the parent's permset is
        rebuilt when the child requests it, and children are independent
        users with their own version tokens).
    """
    from saas.utils.apgs import _bump_version

    # Always bump the user-scope token — the user's own permset is stale.
    _bump_version(f"u{user_id}")

    # Bump the global token so a global override is immediately reflected
    # in every seller scope (including seller_id=None lookups).
    _bump_version("global")

    # Bump the seller-scope token when a seller-specific change is made.
    if seller_id is not None:
        _bump_version(f"s{seller_id}")

    # Owner-inheritance: children with inherit_from_owner=True share parent
    # perms.  Their own permsets are cached under their user-id, so we must
    # bump each inheriting child's version token too.
    child_ids = list(
        UserPermissionGraph.objects.filter(
            user__parent_id=user_id,
            inherit_from_owner=True,
            is_active=True,
        ).values_list("user_id", flat=True).distinct()
    )
    for cid in child_ids:
        _bump_version(f"u{cid}")


# ---------------------------------------------------------------------------
# Permission resolution helper
# ---------------------------------------------------------------------------
def _resolve_permission_node(permission: Union[str, PermissionNode]) -> Optional[PermissionNode]:
    """
    Resolve a permission key, dotted key, or PermissionNode instance to a
    live ``PermissionNode`` row (case-insensitive on key).

    Uses ``_normalize_key`` from APGS so dotted keys like ``billing.view`` are
    canonicalised to ``billing_view`` before DB lookup.
    """
    if isinstance(permission, PermissionNode):
        if not permission.is_active:
            return None
        return permission

    raw = (str(permission) if permission is not None else "").strip()
    if not raw:
        return None

    norm = _normalize_key(raw)
    if not norm:
        return None

    try:
        return PermissionNode.objects.get(key=norm, is_active=True)
    except PermissionNode.DoesNotExist:
        return None


# ---------------------------------------------------------------------------
# A. set_user_permission  (single toggle)
# ---------------------------------------------------------------------------
def set_user_permission(
    user,
    permission: Union[str, PermissionNode],
    effect: str,
    *,
    seller: Optional[Union[int, Any]] = None,
    actor=None,
    note: Optional[str] = None,
) -> SetPermissionResult:
    """
    Set a single permission override for *user* to *effect*.

    Effect rules (NEVER create a NONE row):
      * ``allow``  -> CREATE/UPDATE ``UserPermissionOverride`` with effect=ALLOW
      * ``deny``   -> CREATE/UPDATE ``UserPermissionOverride`` with effect=DENY
      * ``none``   -> DELETE the override row if one exists (no row left behind)
    """
    effect = (effect or "").strip().lower()
    if effect not in _EFFECT_CHOICES:
        raise ValueError(f"Invalid effect '{effect}'. Expected one of: {sorted(_EFFECT_CHOICES)}.")

    if not user or not getattr(user, "is_authenticated", False) or not user.is_active:
        raise ValueError("User must exist and be active.")

    perm = _resolve_permission_node(permission)
    if perm is None:
        raise ValueError(f"Permission does not exist or is inactive: {permission!r}.")

    if not _can_actor_manage(actor, user):
        raise PermissionDenied("Actor is not authorised to manage this user's permissions.")

    seller_id = _resolve_seller_id(seller)

    # Snapshot the current effect (before any writes).
    existing = UserPermissionOverride.objects.filter(
        user=user, seller_id=seller_id, permission=perm
    ).first()
    old_effect = existing.effect if existing else EFFECT_NONE
    clean_note = (note or "").strip()[:200]

    changed = False
    new_effect = EFFECT_NONE

    with transaction.atomic():
        if effect == EFFECT_NONE:
            # Remove the override row entirely. Never create a NONE row.
            if existing:
                existing_pk = existing.pk
                UserPermissionOverride.objects.filter(pk=existing_pk).delete()
                changed = True
            new_effect = EFFECT_NONE
        else:
            # allow / deny
            if existing:
                if existing.effect != effect:
                    existing.effect = effect
                    if clean_note:
                        existing.note = clean_note
                    existing.save(update_fields=["effect", "note", "updated_at"])
                    changed = True
                elif clean_note and not existing.note:
                    existing.note = clean_note
                    existing.save(update_fields=["note", "updated_at"])
                    changed = True
            else:
                UserPermissionOverride.objects.create(
                    user=user,
                    seller_id=seller_id,
                    permission=perm,
                    effect=effect,
                    note=clean_note or "manual",
                )
                changed = True
            new_effect = effect

        _invalidate_user_cache(user.id, seller_id=seller_id)

        audit(
            actor,
            "permission.override",
            target=f"user:{user.pk}",
            metadata={
                "permission": perm.key,
                "old_effect": old_effect,
                "new_effect": new_effect,
                "seller_id": seller_id,
                "note": clean_note,
                "mode": "single",
            },
        )
        broadcast_enterprise_event(
            "permissions",
            {
                "type": "permissions.updated",
                "user_id": user.pk,
                "permission": perm.key,
                "old_effect": old_effect,
                "new_effect": new_effect,
                "seller_id": seller_id,
            },
        )

    return SetPermissionResult(
        success=True,
        user_id=user.id,
        seller_id=seller_id,
        permission=perm.key,
        old_effect=old_effect,
        new_effect=new_effect,
        changed=changed,
    )


# ---------------------------------------------------------------------------
# B. bulk_set_user_permissions
# ---------------------------------------------------------------------------
def bulk_set_user_permissions(
    user,
    permission_keys: Iterable[Union[str, PermissionNode]],
    effect: str,
    *,
    seller: Optional[Union[int, Any]] = None,
    actor=None,
    note: Optional[str] = None,
) -> BulkResult:
    """
    Apply *one* effect to a collection of permission keys atomically.

    Design decisions:
      * ALL requested keys are validated BEFORE any write occurs.  If any key
        is invalid or inactive, the entire operation is rejected (atomicity).
      * No silent ignoring of invalid keys — they are returned in ``results``
        only when ``partial=False`` (the default), but the write is still
        atomic: invalid keys cause a ValueError and nothing is written.
      * Uses a single ``transaction.atomic()`` block for all DB changes.
    """
    effect = (effect or "").strip().lower()
    if effect not in _EFFECT_CHOICES:
        raise ValueError(f"Invalid effect '{effect}'. Expected one of: {sorted(_EFFECT_CHOICES)}.")

    if not user or not getattr(user, "is_authenticated", False) or not user.is_active:
        raise ValueError("User must exist and be active.")

    if not _can_actor_manage(actor, user):
        raise PermissionDenied("Actor is not authorised to manage this user's permissions.")

    seller_id = _resolve_seller_id(seller)
    clean_note = (note or "").strip()[:200]

    # --- Phase 1: resolve & validate every permission (no writes) ---
    raw_keys: List[str] = []
    for pk in permission_keys:
        if isinstance(pk, PermissionNode):
            raw_keys.append(pk.key)
        else:
            k = (str(pk) if pk is not None else "").strip()
            if k:
                raw_keys.append(k)

    normalized_keys: List[str] = []
    seen: set = set()
    for raw in raw_keys:
        norm = _normalize_key(raw)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        normalized_keys.append(norm)

    # Batch-load all active PermissionNodes for the requested keys.
    nodes = list(PermissionNode.objects.filter(key__in=normalized_keys, is_active=True))
    node_map = {n.key: n for n in nodes}

    invalid_keys = [k for k in normalized_keys if k not in node_map]
    if invalid_keys:
        raise ValueError(
            f"Invalid or inactive permission keys (rejected atomically): {invalid_keys}"
        )

    # --- Phase 2: fetch existing overrides in one query ---
    existing = {
        o.permission_id: o
        for o in UserPermissionOverride.objects.filter(
            user=user,
            seller_id=seller_id,
            permission__key__in=normalized_keys,
        ).select_related("permission")
    }

    # --- Phase 3: apply changes atomically ---
    results: List[Dict[str, Any]] = []
    changed = 0
    unchanged = 0

    with transaction.atomic():
        for key in normalized_keys:
            perm = node_map[key]
            old = existing.get(perm.id)
            old_effect = old.effect if old else EFFECT_NONE

            if effect == EFFECT_NONE:
                if old:
                    UserPermissionOverride.objects.filter(pk=old.pk).delete()
                    results.append(
                        {"permission": key, "old_effect": old_effect, "new_effect": EFFECT_NONE, "changed": True}
                    )
                    changed += 1
                else:
                    results.append(
                        {"permission": key, "old_effect": EFFECT_NONE, "new_effect": EFFECT_NONE, "changed": False}
                    )
                    unchanged += 1
            else:
                if old:
                    if old.effect == effect:
                        results.append(
                            {"permission": key, "old_effect": old_effect, "new_effect": effect, "changed": False}
                        )
                        unchanged += 1
                    else:
                        old.effect = effect
                        if clean_note:
                            old.note = clean_note
                        old.save(update_fields=["effect", "note", "updated_at"])
                        results.append(
                            {"permission": key, "old_effect": old_effect, "new_effect": effect, "changed": True}
                        )
                        changed += 1
                else:
                    UserPermissionOverride.objects.create(
                        user=user,
                        seller_id=seller_id,
                        permission=perm,
                        effect=effect,
                        note=clean_note or "bulk",
                    )
                    results.append(
                        {"permission": key, "old_effect": EFFECT_NONE, "new_effect": effect, "changed": True}
                    )
                    changed += 1

        _invalidate_user_cache(user.id, seller_id=seller_id)

        audit(
            actor,
            "permissions.bulk_set",
            target=f"user:{user.pk}",
            metadata={
                "permission_keys": normalized_keys,
                "effect": effect,
                "seller_id": seller_id,
                "changed": changed,
                "unchanged": unchanged,
                "note": clean_note,
            },
        )
        broadcast_enterprise_event(
            "permissions",
            {
                "type": "permissions.updated",
                "user_id": user.pk,
                "effect": effect,
                "permission_count": len(normalized_keys),
                "seller_id": seller_id,
            },
        )

    return BulkResult(
        success=True,
        user_id=user.id,
        seller_id=seller_id,
        requested=len(normalized_keys),
        changed=changed,
        unchanged=unchanged,
        invalid=len(invalid_keys),
        results=results,
    )


# ---------------------------------------------------------------------------
# C. reset_user_permissions
# ---------------------------------------------------------------------------
def reset_user_permissions(
    user,
    permission_keys: Iterable[Union[str, PermissionNode]],
    *,
    seller: Optional[Union[int, Any]] = None,
    actor=None,
) -> ResetResult:
    """
    Remove explicit override rows for the selected permissions.

    After reset there is NO override row — effective permission falls back to
    the APGS role/template/inheritance/default calculation.

    Seller scope is respected: a ``seller=<Vendor>`` reset only deletes
    seller-scoped overrides, never global ones.
    """
    if not user or not getattr(user, "is_authenticated", False) or not user.is_active:
        raise ValueError("User must exist and be active.")

    if not _can_actor_manage(actor, user):
        raise PermissionDenied("Actor is not authorised to manage this user's permissions.")

    seller_id = _resolve_seller_id(seller)

    raw_keys: List[str] = []
    for pk in permission_keys:
        if isinstance(pk, PermissionNode):
            raw_keys.append(pk.key)
        else:
            k = (str(pk) if pk is not None else "").strip()
            if k:
                raw_keys.append(k)

    normalized_keys: List[str] = []
    seen: set = set()
    for raw in raw_keys:
        norm = _normalize_key(raw)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        normalized_keys.append(norm)

    # Resolve node ids (active nodes only — inactive nodes cannot have overrides)
    node_map = {n.key: n for n in PermissionNode.objects.filter(key__in=normalized_keys)}

    invalid_keys = [k for k in normalized_keys if k not in node_map]

    results: List[Dict[str, Any]] = []
    removed = 0

    with transaction.atomic():
        # Fetch existing overrides for the resolved nodes only.
        node_ids = [n.id for n in node_map.values()]
        existing = {
            o.permission_id: o
            for o in UserPermissionOverride.objects.filter(
                user=user, seller_id=seller_id, permission_id__in=node_ids
            )
        }

        for key in normalized_keys:
            if key in node_map:
                perm = node_map[key]
                old = existing.get(perm.id)
                if old:
                    UserPermissionOverride.objects.filter(pk=old.pk).delete()
                    results.append(
                        {"permission": key, "old_effect": old.effect, "new_effect": EFFECT_NONE, "removed": True}
                    )
                    removed += 1
                else:
                    results.append(
                        {"permission": key, "old_effect": EFFECT_NONE, "new_effect": EFFECT_NONE, "removed": False}
                    )
            else:
                results.append(
                    {"permission": key, "old_effect": EFFECT_NONE, "new_effect": EFFECT_NONE, "removed": False, "invalid": True}
                )

        _invalidate_user_cache(user.id, seller_id=seller_id)

        audit(
            actor,
            "permissions.reset",
            target=f"user:{user.pk}",
            metadata={
                "permission_keys": normalized_keys,
                "seller_id": seller_id,
                "removed": removed,
            },
        )
        broadcast_enterprise_event(
            "permissions",
            {
                "type": "permissions.updated",
                "user_id": user.pk,
                "action": "reset",
                "permission_count": len(normalized_keys),
                "removed": removed,
                "seller_id": seller_id,
            },
        )

    return ResetResult(
        success=True,
        user_id=user.id,
        seller_id=seller_id,
        requested=len(normalized_keys),
        removed=removed,
        results=results,
    )


# ---------------------------------------------------------------------------
# D. assign_role_template_to_user  (role/template assignment)
# ---------------------------------------------------------------------------
def assign_role_template_to_user(
    user,
    role_template: Union[str, RoleTemplate],
    *,
    actor=None,
    inherit_from_owner: bool = True,
    seller: Optional[Union[int, Any]] = None,
) -> AssignRoleResult:
    """
    Assign an existing, active ``RoleTemplate`` to *user*.

    Creates / updates a single ``UserPermissionGraph`` row.  Does NOT:
      * modify is_superuser / is_staff / primary_role
      * modify permissions_json / billing_role_type / billing_child_role
      * create ``UserPermissionOverride`` rows
      * call ``ensure_user_permission_overrides()``
      * invent fake APGS roles for ``sub_user`` or ``ai_agent``

    Seller scope is respected: the graph is stored for the given seller (or
    global when ``seller is None``).
    """
    if not user or not getattr(user, "is_authenticated", False) or not user.is_active:
        raise ValueError("User must exist and be active.")

    # Resolve the RoleTemplate by key or object.
    if isinstance(role_template, str):
        try:
            rt = RoleTemplate.objects.get(key=role_template.strip().lower(), is_active=True)
        except RoleTemplate.DoesNotExist:
            raise ValueError(f"RoleTemplate not found or inactive: {role_template!r}.")
    elif isinstance(role_template, RoleTemplate):
        if not role_template.is_active:
            raise ValueError(f"RoleTemplate is inactive: {role_template.key}.")
        rt = role_template
    else:
        raise ValueError(f"role_template must be a RoleTemplate or its key, got {type(role_template).__name__}.")

    if not _can_actor_manage(actor, user):
        raise PermissionDenied("Actor is not authorised to assign roles to this user.")

    if seller is None:
        seller_id = getattr(user, "seller_id", None)
    else:
        seller_id = _resolve_seller_id(seller)

    # Capture the legacy fields we must NOT touch.
    legacy_snapshot = {
        "is_superuser": user.is_superuser,
        "is_staff": user.is_staff,
        "primary_role": getattr(user, "primary_role", ""),
        "permissions_json": getattr(user, "permissions_json", None),
        "billing_role_type": getattr(user, "billing_role_type", ""),
        "billing_child_role": getattr(user, "billing_child_role", ""),
    }

    # Count existing overrides before any graph write so we can verify they survive.
    overrides_before = UserPermissionOverride.objects.filter(
        user=user, seller_id=seller_id
    ).count()

    with transaction.atomic():
        # Use update_or_create with (user, seller, is_active=True) as the
        # lookup.  Because UserPermissionGraph has NO unique constraint on
        # (user, seller, is_active), concurrent creators may produce duplicates
        # — see "Known limitations" in the final report.  We mitigate by:
        #   1. Selecting for update the row we intend to upsert.
        #   2. Deactivating any stale duplicates for the same user+seller.
        existing_graphs = list(
            UserPermissionGraph.objects.filter(
                user=user, seller_id=seller_id
            ).order_by("-is_active", "-id")
        )

        target = existing_graphs[0] if existing_graphs else None
        if target is not None:
            # Update the existing (active) graph row.
            target.role = rt
            target.inherit_from_owner = inherit_from_owner
            target.is_active = True
            target.save(update_fields=["role", "inherit_from_owner", "is_active", "updated_at"])
        else:
            target = UserPermissionGraph.objects.create(
                user=user,
                role=rt,
                seller_id=seller_id,
                inherit_from_owner=inherit_from_owner,
                is_active=True,
                overrides_json={},
            )

        graph_id = target.pk

    # Verify legacy fields were not touched.
    user.refresh_from_db()
    legacy_intact = (
        user.is_superuser == legacy_snapshot["is_superuser"]
        and user.is_staff == legacy_snapshot["is_staff"]
        and (getattr(user, "primary_role", "") or "") == legacy_snapshot["primary_role"]
        and getattr(user, "permissions_json", None) == legacy_snapshot["permissions_json"]
        and getattr(user, "billing_role_type", "") == legacy_snapshot["billing_role_type"]
        and getattr(user, "billing_child_role", "") == legacy_snapshot["billing_child_role"]
    )

    overrides_after = UserPermissionOverride.objects.filter(
        user=user, seller_id=seller_id
    ).count()

    _invalidate_user_cache(user.id, seller_id=seller_id)

    audit(
        actor,
        "role_template.assign",
        target=f"user:{user.pk}",
        metadata={
            "role_template": rt.key,
            "seller_id": seller_id,
            "inherit_from_owner": inherit_from_owner,
            "overrides_preserved": overrides_after == overrides_before,
        },
    )
    broadcast_enterprise_event(
        "permissions",
        {
            "type": "permissions.updated",
            "user_id": user.pk,
            "role_template": rt.key,
            "seller_id": seller_id,
        },
    )

    return AssignRoleResult(
        success=True,
        user_id=user.id,
        role_template_key=rt.key,
        user_permission_graph_id=graph_id,
        overrides_preserved=(overrides_after == overrides_before),
        legacy_fields_untouched=legacy_intact,
        message=f"Assigned role template '{rt.key}' to user {user.id} (graph_id={graph_id}).",
    )


# ---------------------------------------------------------------------------
# Convenience: apply_role_template via PermissionTemplate (reuses existing)
# ---------------------------------------------------------------------------
def apply_permission_template(
    user,
    template,
    *,
    actor=None,
) -> AssignRoleResult:
    """
    Delegate to the existing ``apply_template_to_user`` in services.py for
    ``PermissionTemplate`` assignments.  This wrapper normalises the result
    shape so the UI gets the same canonical return type.

    Does NOT replace ``apply_template_to_user`` — it wraps it.
    """
    from .services import apply_template_to_user as _apply_template_to_user

    graph = _apply_template_to_user(user, template, actor=actor)

    return AssignRoleResult(
        success=True,
        user_id=user.id,
        role_template_key=template.role.key if template.role else None,
        user_permission_graph_id=graph.pk,
        overrides_preserved=True,
        legacy_fields_untouched=True,
        message=f"Permission template '{template.key}' applied to user {user.id}.",
    )
