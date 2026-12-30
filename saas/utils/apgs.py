from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional, Set

from django.core.cache import cache
from django.db.models import Q

from saas.models import (
    RoleTemplate,
    RoleTemplatePermission,
    UserPermissionGraph,
    UserPermissionOverride,
)


# ---------------------------------------------------------------------------
# Cache version tokens (Phase 3 / F13 fix)
#
# LocMemCache has no ``delete_pattern``, so we cannot enumerate every
# ``apgs:permset:...`` key to invalidate them.  Instead we maintain a small
# set of integer "version tokens" (one per scope).  When a permission
# change occurs the relevant token is atomically incremented via
# ``cache.incr``; cache keys embed the *current* token value, so bumping a
# token automatically invalidates every cached entry that depended on it.
#
# Token hierarchy:
#   apgs:version:global          — bumped by every global / ABAC-wide change
#   apgs:version:s{seller_id}    — bumped by seller-scoped changes
#   apgs:version:u{user_id}      — bumped by user-scoped changes
#
# Effective cache key:
#   apgs:v{vg}:vs{svs}:vu{uv}:permset:u{user_id}:s{seller_id or 0}:d{depth}
#
# This guarantees:
#   * global invalidate -> every entry (vg changes)
#     seller-specific invalidate -> only that seller's entries (svs changes)
#     user-specific invalidate -> only that user's entries (uv changes)
# ---------------------------------------------------------------------------
_CACHE_VERSION_PREFIX = "apgs:version"


def _version_key(scope: str) -> str:
    return f"{_CACHE_VERSION_PREFIX}:{scope}"


def _get_version(scope: str) -> int:
    """Return the current version token for *scope*, initialising to 1.

    Uses ``cache.get`` (a read-only operation) so reading the cache never
    bumps the version.  The token is stored with ``timeout=None`` (persistent)
    so it survives normal key eviction and can be atomically incremented.
    """
    key = _version_key(scope)
    v = cache.get(key)
    if v is None:
        cache.set(key, 1, timeout=None)
        return 1
    return int(v)


def _bump_version(scope: str) -> int:
    """Atomically increment the version token for *scope*.

    Falls back to ``set`` if the key does not exist yet (first write).
    Returns the new version value.
    """
    key = _version_key(scope)
    try:
        return cache.incr(key)
    except (ValueError, KeyError):
        cache.set(key, 1, timeout=None)
        return 1


def _build_cache_key(user_id: int, seller_id: Optional[int], depth: int) -> str:
    """Build a depth-safe, version-scoped cache key.

    The key embeds:
      * ``vg``  — global version token
      * ``vs``  — seller-scope version token
      * ``vu``  — user-scope version token
      * ``d{depth}`` — recursion depth (F5 fix)

    All three version tokens must match for a cache hit, so bumping any
    relevant scope token immediately invalidates stale entries without
    requiring ``delete_pattern``.
    """
    vg = _get_version("global")
    sv_scope = f"s{seller_id or 0}"
    sv = _get_version(sv_scope)
    uv = _get_version(f"u{user_id}")
    return (
        f"apgs:vg{vg}:vs{sv}:vu{uv}:permset:"
        f"u{user_id}:s{seller_id or 0}:d{depth}"
    )


@dataclass(frozen=True)
class _PermSet:
    allow: Set[str]
    deny: Set[str]


def _normalize_key(key: str) -> str:
    k = (key or "").strip()
    if not k:
        return ""
    # Canonical storage-friendly key.
    if not (k.startswith("feature.") or k.startswith("feature:")) and "." in k:
        k = k.replace(".", "_")
    return k


def _extract_overrides(overrides_json: object) -> tuple[Set[str], Set[str]]:
    allow: Set[str] = set()
    deny: Set[str] = set()
    if not overrides_json:
        return allow, deny

    # Supported shapes:
    # 1) {"allow": [...], "deny": [...]}
    # 2) {"order_create": true, "ledger_post": false}
    # 3) {"order_create": "allow", "ledger_post": "deny"}
    if isinstance(overrides_json, dict):
        if isinstance(overrides_json.get("allow"), (list, tuple, set)):
            allow |= {_normalize_key(x) for x in overrides_json.get("allow") if _normalize_key(str(x))}
        if isinstance(overrides_json.get("deny"), (list, tuple, set)):
            deny |= {_normalize_key(x) for x in overrides_json.get("deny") if _normalize_key(str(x))}
        for k, v in overrides_json.items():
            if k in {"allow", "deny"}:
                continue
            kk = _normalize_key(str(k))
            if not kk:
                continue
            if v in {True, 1, "1", "true", "yes", "on", "allow"}:
                allow.add(kk)
            if v in {False, 0, "0", "false", "no", "off", "deny"}:
                deny.add(kk)
    return allow, deny


def _build_permset_for_user(user, *, seller_id: Optional[int], depth: int = 0) -> _PermSet:
    if not user or not getattr(user, "is_authenticated", False):
        return _PermSet(set(), set())

    cache_key = _build_cache_key(user.id, seller_id, depth)
    cached = cache.get(cache_key)
    if isinstance(cached, dict) and "allow" in cached and "deny" in cached:
        return _PermSet(set(cached["allow"]), set(cached["deny"]))

    allow: Set[str] = set()
    deny: Set[str] = set()

    # Active graphs for this seller or global (seller is NULL).
    graphs = (
        UserPermissionGraph.objects.filter(user=user, is_active=True)
        .filter(Q(seller_id=seller_id) | Q(seller__isnull=True))
        .select_related("role")
        .order_by("-id")
    )

    # Attach a role by `primary_role` if admin hasn't created a graph row.
    primary_role = (getattr(user, "primary_role", "") or "").strip().lower()
    if primary_role:
        rt = RoleTemplate.objects.filter(key=primary_role, is_active=True).first()
        if rt:
            allow.add(f"__role__:{rt.id}")  # marker

    # Role edges
    role_ids: Set[int] = {g.role_id for g in graphs if g.role_id}  # type: ignore[arg-type]
    # marker role from primary_role
    for marker in list(allow):
        if marker.startswith("__role__:"):
            try:
                role_ids.add(int(marker.split(":", 1)[1]))
            except Exception:
                pass
            allow.discard(marker)

    if role_ids:
        edges = (
            RoleTemplatePermission.objects.filter(role_id__in=list(role_ids))
            .select_related("permission")
            .only("effect", "permission__key")
        )
        for e in edges:
            key = _normalize_key(getattr(e.permission, "key", ""))
            if not key:
                continue
            if e.effect == RoleTemplatePermission.EFFECT_DENY:
                deny.add(key)
            else:
                allow.add(key)

    # Overrides (deny wins)
    for g in graphs:
        a2, d2 = _extract_overrides(getattr(g, "overrides_json", None))
        allow |= a2
        deny |= d2

    # No-code row-based overrides (stronger than JSON overrides; deny wins)
    try:
        row_overrides = (
            UserPermissionOverride.objects.filter(user=user)
            .filter(Q(seller_id=seller_id) | Q(seller__isnull=True))
            .select_related("permission")
        )
        for row in row_overrides:
            k = _normalize_key(getattr(row.permission, "key", ""))
            if not k:
                continue
            if row.effect == UserPermissionOverride.EFFECT_DENY:
                deny.add(k)
            elif row.effect == UserPermissionOverride.EFFECT_ALLOW:
                allow.add(k)
    except Exception:
        pass

    # Inheritance from owner/parent (single level, safe recursion guard)
    if depth < 1:
        inherit = graphs.filter(inherit_from_owner=True).exists()
        parent = getattr(user, "parent", None)
        if inherit and parent:
            parent_set = _build_permset_for_user(parent, seller_id=seller_id, depth=depth + 1)
            allow |= parent_set.allow
            deny |= parent_set.deny

    # Deny precedence
    allow -= deny

    cache.set(cache_key, {"allow": list(allow), "deny": list(deny)}, 30)
    return _PermSet(allow=allow, deny=deny)


# ---------------------------------------------------------------------------
# Three-outcome decision API (Phase 1B / F9 & F10 fix)
#
# ``apgs_has_permission`` collapses the resolver to a boolean, which hides the
# difference between "APGS explicitly denies" and "APGS says nothing".  Legacy
# ``permissions_json`` overlays used to be evaluated BEFORE the APGS lookup, so
# a stored ``True`` could grant (F9) and a stored ``False`` could veto (F10) a
# permission APGS explicitly denies/allows.  ``apgs_decision`` exposes the
# three distinct outcomes so callers can give an explicit APGS decision
# authority over the legacy overlay while keeping the legacy overlay (and every
# compatibility layer below it) in force when APGS has no opinion.
#
#   APGS_ALLOW       -> explicit grant (row/role/json override, wildcard, owner)
#   APGS_DENY        -> explicit refusal (deny always wins inside APGS)
#   APGS_NO_DECISION -> APGS has no state for this key; lower layers decide
# ---------------------------------------------------------------------------
APGS_ALLOW = "allow"
APGS_DENY = "deny"
APGS_NO_DECISION = "no_decision"


def apgs_decision(user, key: str, *, seller_id: Optional[int] = None) -> str:
    """
    Resolve *user*/*key* to one of ``APGS_ALLOW`` / ``APGS_DENY`` /
    ``APGS_NO_DECISION``.

    - Canonical keys (underscored) are stored and compared.
    - Dotted keys may be used by callers and are normalized.
    - Superuser / staff / owner are explicit ALLOW bypasses before any state
      is consulted (preserves the documented bypasses).

    This is the exact evaluation order that ``apgs_has_permission`` has always
    implemented; only the return shape changes (bool -> three outcomes).
    """
    k = _normalize_key(key)
    if not k:
        return APGS_NO_DECISION

    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return APGS_ALLOW

    if (getattr(user, "primary_role", "") or "").strip().lower() == "owner":
        return APGS_ALLOW

    sid = seller_id
    if sid is None:
        sid = getattr(user, "seller_id", None)

    permset = _build_permset_for_user(user, seller_id=sid)
    if k in permset.deny:
        return APGS_DENY
    if k in permset.allow:
        return APGS_ALLOW

    # Parent-key wildcarding: if role grants `order` then allow `order_create`.
    prefix = k.split("_", 1)[0]
    if prefix and prefix in permset.allow and prefix not in permset.deny:
        return APGS_ALLOW
    return APGS_NO_DECISION


def apgs_has_permission(user, key: str, *, seller_id: Optional[int] = None) -> bool:
    """
    Advanced permission resolver.

    - Canonical keys (underscored) are stored and compared.
    - Dotted keys may be used by callers and are normalized.

    Boolean convenience wrapper over :func:`apgs_decision`: True only on
    ``APGS_ALLOW``.  Both ``APGS_DENY`` and ``APGS_NO_DECISION`` are False,
    exactly as before the three-outcome API existed.
    """
    return apgs_decision(user, key, seller_id=seller_id) == APGS_ALLOW
