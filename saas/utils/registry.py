from __future__ import annotations

from collections import OrderedDict
from typing import Any, Dict, List

from django.db import transaction
from django.db.models import Q

from saas.models import PermissionNode, UserPermissionOverride


@transaction.atomic
def ensure_user_permission_overrides(user, *, seller=None) -> dict:
    """
    Ensure every active PermissionNode appears for the user as a toggle row.

    This enables the required no-code behavior:
    - new permission nodes automatically appear in admin panel
    - admin can allow/deny without any code changes
    """
    if not user or not getattr(user, "is_authenticated", False):
        return {"created": 0}

    seller_id = getattr(seller, "id", None) if seller is not None else getattr(user, "seller_id", None)
    created = 0

    existing = set(
        UserPermissionOverride.objects.filter(user=user)
        .filter(Q(seller_id=seller_id) | Q(seller__isnull=True))
        .values_list("permission_id", flat=True)
    )
    for p in PermissionNode.objects.filter(is_active=True):
        if p.id in existing:
            continue
        UserPermissionOverride.objects.create(user=user, seller_id=seller_id, permission=p, effect=UserPermissionOverride.EFFECT_NONE, note="auto")
        created += 1
    return {"created": created}


# ---------------------------------------------------------------------------
# STEP 2A: Read-only APGS permission matrix
# ---------------------------------------------------------------------------

def build_permission_matrix_for_user(user, seller=None) -> Dict[str, Any]:
    """
    Read-only APGS permission matrix for a single user (Step 2A).

    Inspects the *existing* active state of PermissionNode / RoleTemplate /
    RoleTemplatePermission / UserPermissionGraph / UserPermissionOverride and
    returns one row per active PermissionNode.

    This helper performs SELECTs only. It never creates or updates:
        - UserPermissionGraph rows
        - UserPermissionOverride rows
        - permissions_json
        - primary_role / billing_role_type
    and does not touch the APGS permission cache as a write side effect that
    matters (it reuses the existing APGS read resolver).

    Row contract (one per active PermissionNode):
        id              PermissionNode.pk
        key             PermissionNode.key (canonical, as stored)
        label           PermissionNode.label
        module          PermissionNode.module
        role_granted    bool  -- True if an active role (graph role or the
                                   primary_role fallback) grants this node
                                   via an `allow` edge
        role_effect     "allow" | "deny" | ""   (effect of the role edge)
        role_source     RoleTemplate.label that grants it ("" if none)
        override_effect "allow" | "deny" | "none" (most specific UserPermissionOverride)
        effective       bool  -- matches apgs_has_permission(user, key)

    Returns:
        {
          "rows": [row, ...],                          # ordered by module, key
          "by_module": [{"module": str, "rows": [row, ...]}, ...],
          "counters": {"total", "role_granted", "explicit_allow",
                       "explicit_deny", "effective"},
        }
    """
    from saas.models import (
        PermissionNode,
        RoleTemplate,
        RoleTemplatePermission,
        UserPermissionGraph,
        UserPermissionOverride,
    )
    from saas.utils.apgs import _build_permset_for_user, _normalize_key, _build_cache_key

    # --- Seller scope (Phase A tenancy) ---
    if seller is None:
        seller_id = getattr(user, "seller_id", None) if user else None
    else:
        seller_id = getattr(seller, "id", None)

    is_authed = bool(user and getattr(user, "is_authenticated", False))

    # Short-circuit: no authenticated user -> empty matrix.
    # This is intentionally NOT the "authenticated user with no graph" case
    # (which still returns the full 86-row universe, all effective False per
    # Step 2A spec point 8). None / AnonymousUser / garbage objects get a
    # zero-row matrix so the Access tab never renders junk and the helper
    # performs no DB writes for invalid input.
    if not is_authed:
        return {
            "rows": [],
            "by_module": [],
            "counters": {
                "total": 0,
                "role_granted": 0,
                "explicit_allow": 0,
                "explicit_deny": 0,
                "effective": 0,
            },
        }

    # --- Universe: every active PermissionNode (the matrix backbone) ---
    nodes = list(
        PermissionNode.objects.filter(is_active=True)
        .order_by("module", "key")
        .values("id", "key", "label", "module")
    )

    # Short-circuit bypasses that apgs_has_permission applies before the
    # permset lookup -- replicated here so `effective` stays consistent and we
    # avoid an unnecessary (cached) resolution + cache write for owners/admins.
    owner_bypass = bool(
        is_authed
        and (getattr(user, "is_superuser", False) or getattr(user, "is_staff", False))
        or (is_authed and (getattr(user, "primary_role", "") or "").strip().lower() == "owner")
    )

    # --- Effective allow/deny (single canonical APGS resolution) ---
    # Reuses the authoritative APGS resolver so `effective` is guaranteed to
    # agree with apgs_has_permission() without calling it N times in a loop.
    #
    # The resolver caches permsets under `apgs:vg{vg}:vs{vs}:vu{vu}:permset:u<user_id>:s<seller>:d<depth>`.
    # In long-lived processes (tests, dev server) a stale entry for a
    # recycled user_id would make the matrix disagree with live DB state, so
    # we invalidate exactly the key we are about to recompute. This is a cache
    # operation only -- no DB row is created, updated, or deleted.
    from django.core.cache import cache as _cache

    _cache_key = _build_cache_key(user.id, seller_id, depth=0)
    _cache.delete(_cache_key)

    allow_set: set = set()
    deny_set: set = set()
    if is_authed and not owner_bypass:
        try:
            permset = _build_permset_for_user(user, seller_id=seller_id)
            allow_set = set(permset.allow)
            deny_set = set(permset.deny)
        except Exception:
            allow_set, deny_set = set(), set()

    # --- Role resolution: active graphs + primary_role fallback ---
    # Mirrors apgs._build_permset_for_user role-id collection exactly.
    user_role_ids: set = set()
    if is_authed:
        graphs = list(
            UserPermissionGraph.objects.filter(user=user, is_active=True)
            .filter(Q(seller_id=seller_id) | Q(seller__isnull=True))
            .select_related("role")
            .order_by("-id")
        )
        for g in graphs:
            if g.role_id and getattr(g, "role", None) is not None:
                user_role_ids.add(g.role_id)

        primary_role = (getattr(user, "primary_role", "") or "").strip().lower()
        if primary_role:
            rt = RoleTemplate.objects.filter(key=primary_role, is_active=True).first()
            if rt:
                user_role_ids.add(rt.id)

    # --- Role edges for the user's roles (one bulk query) ---
    # node_key -> set of effects ("allow"/"deny")
    role_effect_by_key: Dict[str, set] = {}
    role_source_by_key: Dict[str, str] = {}
    if user_role_ids:
        edges = list(
            RoleTemplatePermission.objects.filter(role_id__in=list(user_role_ids))
            .order_by("effect", "role__label", "permission__key")
            .values("role__label", "permission__key", "effect")
        )
        for e in edges:
            pkey = e.get("permission__key")
            if not pkey:
                continue
            norm = _normalize_key(pkey)
            if not norm:
                continue
            eff = e.get("effect") or RoleTemplatePermission.EFFECT_ALLOW
            bucket = role_effect_by_key.setdefault(norm, set())
            bucket.add(eff)
            label = (e.get("role__label") or "").strip() or norm
            # Display an allow-granting role's label first (allow is ordered
            # before deny by the query above); fall back to the deny role.
            if "allow" in role_effect_by_key[norm]:
                role_source_by_key.setdefault(norm, label)
            else:
                role_source_by_key.setdefault(norm, label)

    # --- Override resolution (UserPermissionOverride, per-node display) ---
    # Most-specific scope wins for display: seller-specific overrides global.
    override_by_key: Dict[str, str] = {}
    if is_authed:
        if seller_id is not None:
            for pkey, effect in UserPermissionOverride.objects.filter(
                user=user, seller__isnull=True
            ).values_list("permission__key", "effect"):
                norm = _normalize_key(pkey or "")
                if norm:
                    override_by_key[norm] = effect  # allow | deny | none
            for pkey, effect in UserPermissionOverride.objects.filter(
                user=user, seller_id=seller_id
            ).values_list("permission__key", "effect"):
                norm = _normalize_key(pkey or "")
                if norm:
                    override_by_key[norm] = effect
        else:
            for pkey, effect in UserPermissionOverride.objects.filter(
                user=user, seller__isnull=True
            ).values_list("permission__key", "effect"):
                norm = _normalize_key(pkey or "")
                if norm:
                    override_by_key[norm] = effect

    # --- Assemble rows ---
    rows: List[Dict[str, Any]] = []
    for n in nodes:
        key = n["key"] or ""
        norm = _normalize_key(key)

        bucket = role_effect_by_key.get(norm, set())
        has_allow = "allow" in bucket
        has_deny = "deny" in bucket
        role_granted = bool(has_allow)
        role_effect = "allow" if has_allow else ("deny" if has_deny else "")
        role_source = role_source_by_key.get(norm, "")

        ov = override_by_key.get(norm)
        override_effect = ov if ov in ("allow", "deny") else "none"

        # effective: mirror apgs_has_permission() using the precomputed sets.
        if owner_bypass:
            effective = True
        elif not norm:
            effective = False
        elif norm in deny_set:
            effective = False
        elif norm in allow_set:
            effective = True
        else:
            # Parent-key wildcard (same heuristic as apgs_has_permission).
            prefix = norm.split("_", 1)[0]
            effective = bool(prefix and prefix in allow_set and prefix not in deny_set)

        rows.append(
            {
                "id": n["id"],
                "key": key,
                "label": n["label"],
                "module": n["module"] or "",
                "role_granted": role_granted,
                "role_effect": role_effect,
                "role_source": role_source,
                "override_effect": override_effect,
                "effective": effective,
            }
        )

    # Build by_module preserving first-appearance order of modules as they
    # appear in `rows` (already ordered by module, key).
    grouped: "OrderedDict[str, List[Dict[str, Any]]]" = OrderedDict()
    for r in rows:
        grouped.setdefault(r["module"] or "general", []).append(r)
    by_module = [{"module": m, "rows": rs} for m, rs in grouped.items()]

    counters = {
        "total": len(rows),
        "role_granted": sum(1 for r in rows if r["role_granted"]),
        "explicit_allow": sum(1 for r in rows if r["override_effect"] == "allow"),
        "explicit_deny": sum(1 for r in rows if r["override_effect"] == "deny"),
        "effective": sum(1 for r in rows if r["effective"]),
    }

    return {
        "rows": rows,
        "by_module": by_module,
        "counters": counters,
    }

