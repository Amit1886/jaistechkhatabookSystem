"""
Step 2B-B: Read model for the interactive Enterprise RBAC admin UI.

This module is READ-ONLY.  It never writes ``UserPermissionOverride`` or
``UserPermissionGraph``; every write must go through
:mod:`enterprise_control.rbac_service` (Step 2B-A).  Its only job is to turn the
existing Step 2A matrix
(:func:`saas.utils.registry.build_permission_matrix_for_user`) plus the
``RoleTemplate`` catalogue into one JSON-ready payload that a UI can render
without hard-coding a single permission key.

Design notes
------------
* Every permission shown is a real, active ``PermissionNode``.  Nothing is
  invented: the action catalogue and the platform catalogue are *derived* from
  the nodes that actually exist, so a node added later appears automatically.
* ``conditions`` is emitted per row from the real Step 2C-A ABAC backend via
  :func:`get_permission_conditions_map` (one bulk pass for the whole matrix).
  It is an empty list when no ABAC rule applies, and the UI already renders it,
  so the payload contract and the template are unchanged.
* Step 2C-B adds ``abac`` per row: a compact *visual* state (``No Conditions`` /
  ``1 Condition`` / ``ABAC Restricted`` / ``ABAC Deny`` …) plus a search string
  built from human condition text.  It is derived from the same single bulk
  query as ``conditions`` and carries no raw condition JSON, so the matrix can
  show a badge without a per-row request.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from django.db.models import Count, Q

from saas.models import (
    PermissionNode,
    RoleTemplate,
    RoleTemplatePermission,
    UserPermissionGraph,
)

# Canonical action vocabulary, in display order.  A node belongs to an action
# only when its key actually ends with (or starts with) that action token.
ACTIONS: tuple = ("view", "create", "edit", "delete", "print", "export", "approve")

# Modules whose ``<module>_access`` node represents a *platform* gate.
PLATFORM_MODULES: frozenset = frozenset({"web", "app", "pos", "kiosk", "api"})

# Display-only friendly names for the platform gates.  These are labels, never
# keys: the key always comes from the live PermissionNode.
PLATFORM_LABELS: Dict[str, str] = {
    "web": "Web",
    "app": "Mobile",
    "pos": "POS",
    "kiosk": "Kiosk",
    "api": "API",
}

EFFECT_ALLOW = "allow"
EFFECT_DENY = "deny"
EFFECT_NONE = "none"


# ---------------------------------------------------------------------------
# Derivation helpers
# ---------------------------------------------------------------------------
def action_for_key(key: str) -> str:
    """
    Return the CRUD-ish action for a permission key, or ``""``.

    ``billing_view``    -> "view"
    ``billing_view``    <- also matched by a leading token (``print_billing``)
    ``web_access``      -> ""   (platform gate, handled separately)
    """
    k = (key or "").strip().lower()
    if not k:
        return ""
    tail = k.rsplit("_", 1)[-1]
    if tail in ACTIONS:
        return tail
    head = k.split("_", 1)[0]
    if head in ACTIONS:
        return head
    return ""


def platform_for_key(key: str, module: str) -> str:
    """Return the platform slug (``web``/``app``/``pos``/``kiosk``/``api``) or ``""``."""
    k = (key or "").strip().lower()
    m = (module or "").strip().lower()
    if m not in PLATFORM_MODULES:
        return ""
    if k.rsplit("_", 1)[-1] != "access":
        return ""
    if k != f"{m}_access":
        return ""
    return m


# ---------------------------------------------------------------------------
# Step 2C (ABAC) extension point
# ---------------------------------------------------------------------------
def serialize_abac_rules(rules) -> List[Dict[str, Any]]:
    """
    Serialize ABAC rules into the payload shape the RBAC UI already renders.

    The structure is JSON-safe by construction: only scalars and the already
    validated ``conditions`` list (plain dicts of scalars) are emitted.
    """
    out: List[Dict[str, Any]] = []
    for r in rules:
        out.append(
            {
                "id": r.id,
                "effect": r.effect,
                "logic": r.logic,
                "priority": r.priority,
                "conditions": r.conditions if isinstance(r.conditions, list) else [],
                "is_active": r.is_active,
            }
        )
    return out


def get_permission_conditions_map(
    user,
    keys,
    *,
    seller=None,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Bulk form of :func:`get_permission_conditions`.

    Resolves the ABAC rules for *every* key in *keys* with a **constant** number
    of queries (one role/targeting resolution, one PermissionNode lookup, one
    ABACRule lookup), independent of how many permissions are requested.

    This is what :func:`build_rbac_ui_payload` uses to attach ``conditions`` to
    all 86 matrix rows.  The previous per-row call cost ~3 queries per row
    (≈260 extra queries for a single matrix request); this keeps the Step 2A
    matrix optimisation intact.

    Returns ``{key: [serialized_rule, …]}``; keys with no applicable rule are
    omitted, and the caller substitutes an empty list.
    """
    from enterprise_control.abac_service import (
        ABACTargetingContext,
        get_applicable_rules_map,
    )

    if not user or not getattr(user, "is_authenticated", False):
        return {}

    key_list = list(keys)
    if not key_list:
        return {}

    seller_id = _seller_id_for(user, seller)
    targeting = ABACTargetingContext.resolve(user, seller_id)
    rules_by_key = get_applicable_rules_map(
        user, key_list, seller_id=seller_id, targeting=targeting
    )

    return {k: serialize_abac_rules(v) for k, v in rules_by_key.items()}


def get_permission_conditions(user, key: str, *, seller=None) -> List[Dict[str, Any]]:
    """
    Return the ABAC conditions attached to a permission for this user.

    Reads real serialized ABAC rules from the Step 2C-A backend
    (:mod:`enterprise_control.abac_service`) for active rules that apply to
    *user* / *key* / *seller*.  Returns an empty list when no ABAC rules apply,
    so RBAC-only behaviour is fully preserved.

    The rest of the payload (and the template) already carries ``conditions``
    per row, so ABAC is added without changing the matrix contract.

    This is the single-key convenience form.  Callers rendering the whole
    matrix should use :func:`get_permission_conditions_map` instead so the
    role/targeting resolution is not repeated per row.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return []

    return get_permission_conditions_map(user, [key], seller=seller).get(key, [])


def _rules_by_key(user, keys, *, seller=None) -> Dict[str, List[Any]]:
    """
    Step 2C-B: one batched query for **every applicable rule** (active *and*
    disabled) for the requested permission keys.

    Kept as a thin, lazy-importing wrapper so :mod:`enterprise_control.rbac_ui`
    keeps working when the ABAC app is unavailable, and so the query count for
    the whole matrix stays constant (one targeting resolution + one
    PermissionNode lookup + one ABACRule lookup) regardless of row count.
    """
    if not user or not getattr(user, "is_authenticated", False) or not keys:
        return {}

    from enterprise_control.abac_ui import build_rules_map

    seller_id = _seller_id_for(user, seller)
    return build_rules_map(user, keys, seller_id=seller_id, active_only=False)


def summarize_row_rules(rules) -> Dict[str, Any]:
    """
    Lazy re-export of :func:`enterprise_control.abac_ui.summarize_row_rules`.

    Present so :func:`build_rbac_ui_payload` degrades to "no ABAC" instead of
    raising if the ABAC read model ever fails to import.
    """
    try:
        from enterprise_control.abac_ui import summarize_row_rules as _impl
    except Exception:  # pragma: no cover - defensive only
        return {
            "state": "none", "label": "No Conditions", "tone": "light",
            "count": 0, "active": 0, "allow": 0, "deny": 0, "disabled": 0,
            "detail": "", "search": "no conditions",
        }
    return _impl(rules)


# ---------------------------------------------------------------------------
# Role catalogue
# ---------------------------------------------------------------------------
def _role_grant_counts(role_ids: List[int]) -> Dict[int, int]:
    if not role_ids:
        return {}
    rows = (
        RoleTemplatePermission.objects.filter(
            role_id__in=role_ids, effect=RoleTemplatePermission.EFFECT_ALLOW
        )
        .values("role_id")
        .annotate(n=Count("id"))
    )
    return {int(r["role_id"]): int(r["n"]) for r in rows}


def list_role_templates(*, include_counts: bool = True) -> List[Dict[str, Any]]:
    """
    Every active ``RoleTemplate``, with the number of permissions it grants.

    Read-only.  Used to populate the "Role Template" control in the UI.
    """
    roles = list(RoleTemplate.objects.filter(is_active=True).order_by("key"))
    counts = _role_grant_counts([r.id for r in roles]) if include_counts else {}
    return [
        {
            "key": r.key,
            "label": r.label,
            "is_system": bool(r.is_system),
            "granted_count": counts.get(r.id, 0),
        }
        for r in roles
    ]


def _seller_id_for(user, seller) -> Optional[int]:
    if seller is not None:
        return getattr(seller, "id", seller if isinstance(seller, int) else None)
    return getattr(user, "seller_id", None) if user else None


def current_role_for(user, seller=None) -> Dict[str, Any]:
    """
    Resolve the role that is actually in effect for *user*.

    Mirrors the APGS role-id collection order used by
    ``build_permission_matrix_for_user``: active ``UserPermissionGraph`` rows for
    the seller scope, then the ``primary_role`` fallback.  Read-only.
    """
    empty = {
        "key": "",
        "label": "",
        "is_system": False,
        "origin": "",
        "graph_id": None,
        "inherit_from_owner": False,
        "granted_count": 0,
    }
    if not user or not getattr(user, "is_authenticated", False):
        return empty

    seller_id = _seller_id_for(user, seller)

    graph = (
        UserPermissionGraph.objects.filter(user=user, is_active=True)
        .filter(Q(seller_id=seller_id) | Q(seller__isnull=True))
        .select_related("role")
        .order_by("-id")
        .first()
    )
    role = getattr(graph, "role", None) if graph is not None else None
    origin = "graph"

    if role is None:
        primary = (getattr(user, "primary_role", "") or "").strip().lower()
        if primary:
            role = RoleTemplate.objects.filter(key=primary, is_active=True).first()
            origin = "primary_role"

    if role is None:
        return empty

    counts = _role_grant_counts([role.id])
    return {
        "key": role.key,
        "label": role.label,
        "is_system": bool(role.is_system),
        "origin": origin,
        "graph_id": getattr(graph, "id", None) if graph is not None else None,
        "inherit_from_owner": bool(getattr(graph, "inherit_from_owner", False)) if graph is not None else False,
        "granted_count": counts.get(role.id, 0),
    }


# ---------------------------------------------------------------------------
# Main payload
# ---------------------------------------------------------------------------
def build_rbac_ui_payload(user, seller=None) -> Dict[str, Any]:
    """
    Build the complete JSON-ready payload for the interactive RBAC admin UI.

    Composes:
      * the Step 2A read-only matrix (``rows`` / ``by_module`` / ``counters``)
      * the derived action catalogue (only actions that exist)
      * the derived platform gates (only ``<platform>_access`` nodes that exist)
      * the current role + the assignable role catalogue

    Performs SELECTs only.
    """
    from saas.utils.registry import build_permission_matrix_for_user

    try:
        matrix = build_permission_matrix_for_user(user, seller=seller)
    except Exception:
        matrix = {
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

    role = current_role_for(user, seller=seller)
    seller_id = _seller_id_for(user, seller)
    if seller_id is None:
        scope_label = "Global"
    else:
        obj = seller if seller is not None else getattr(user, "seller", None)
        scope_label = str(getattr(obj, "name", "") or f"Seller #{seller_id}")

    # Step 2C (ABAC): resolve every row's conditions in ONE bulk pass.
    # A per-row ``get_permission_conditions()`` call would cost ~3 queries per
    # row (≈260 extra queries for the 86-node universe), which is exactly the
    # N+1 pattern the matrix is built to avoid.
    #
    # Step 2C-B: the same single bulk query also yields the *disabled* rules,
    # so the per-row ABAC badge (active allow / active deny / all off / none)
    # and the drawer's rule list are both served without a second round trip
    # and without an extra query.  ``build_rules_map`` uses the evaluator's own
    # seller + targeting scope, so another seller's or another user's private
    # rule can never appear in this payload.
    all_keys = [r.get("key") or "" for r in matrix["rows"]]
    conditions_by_key = _rules_by_key(user, all_keys, seller=seller)

    rows: List[Dict[str, Any]] = []
    for r in matrix["rows"]:
        key = r.get("key") or ""
        module = r.get("module") or ""
        raw_rules = conditions_by_key.get(key, [])
        rows.append(
            {
                "key": key,
                "label": r.get("label") or key,
                "module": module,
                "action": action_for_key(key),
                "platform": platform_for_key(key, module),
                "role_granted": bool(r.get("role_granted")),
                "role_effect": r.get("role_effect") or "",
                "role_source": r.get("role_source") or "",
                "override_effect": r.get("override_effect") or EFFECT_NONE,
                "effective": bool(r.get("effective")),
                "scope": scope_label,
                "role_key": role["key"],
                "role_label": role["label"],
                # Step 2C (ABAC) extension point — real backend conditions.
                "conditions": [serialize_abac_rules([x])[0] for x in raw_rules if x.is_active],
                # Step 2C-B visual ABAC state for the matrix badge (never JSON).
                "abac": summarize_row_rules(raw_rules),
            }
        )

    modules: List[Dict[str, Any]] = []
    for group in matrix["by_module"]:
        modules.append({"module": group.get("module") or "general", "count": len(group.get("rows") or [])})

    used_actions: List[str] = []
    action_counts: Dict[str, int] = {}
    for row in rows:
        act = row["action"]
        if act and act not in action_counts:
            used_actions.append(act)
            action_counts[act] = 0
        if act:
            action_counts[act] += 1
    # Keep the canonical order even if the DB happens to differ.
    used_actions = [a for a in ACTIONS if a in action_counts]

    platforms = [
        {
            "key": row["key"],
            "label": PLATFORM_LABELS.get(row["platform"], row["label"]),
            "platform": row["platform"],
            "node_label": row["label"],
            "effective": row["effective"],
            "override_effect": row["override_effect"],
            "role_effect": row["role_effect"],
        }
        for row in rows
        if row["platform"]
    ]

    counters = dict(matrix["counters"]) or {}
    counters.setdefault("total", len(rows))
    counters.setdefault("role_granted", 0)
    counters.setdefault("explicit_allow", 0)
    counters.setdefault("explicit_deny", 0)
    counters.setdefault("effective", 0)
    counters["inherited"] = sum(
        1 for row in rows if row["override_effect"] == EFFECT_NONE and bool(row["role_effect"])
    )
    counters["not_assigned"] = sum(
        1 for row in rows if row["override_effect"] == EFFECT_NONE and not row["role_effect"]
    )

    # Step 2C-B: RBAC / ABAC / effective split for the summary header.
    all_rules = [r for rs in conditions_by_key.values() for r in rs]
    active_rules = [r for r in all_rules if r.is_active]
    counters["abac_rules"] = len(active_rules)
    counters["abac_allow"] = sum(1 for r in active_rules if r.effect == "allow")
    counters["abac_deny"] = sum(1 for r in active_rules if r.effect == "deny")
    counters["abac_conditions"] = sum(len(r.conditions or []) for r in active_rules)
    counters["abac_restricted"] = sum(
        1 for row in rows if row["abac"]["state"] == "restricted"
    )
    counters["abac_denied"] = sum(1 for row in rows if row["abac"]["state"] == "deny")
    counters["effective_with_abac"] = sum(
        1 for row in rows
        if row["effective"] and row["abac"]["state"] in ("restricted", "deny")
    )

    return {
        "user_id": getattr(user, "id", None),
        "scope": scope_label,
        "rows": rows,
        "by_module": [
            {
                "module": g.get("module") or "general",
                "keys": [r.get("key") or "" for r in (g.get("rows") or [])],
                # Full row objects so the template can render each module block in
                # a single pass (no O(n^2) key lookup across 86 nodes).
                "rows": [dict(r) for r in rows if (r["module"] or "general") == (g.get("module") or "general")],
            }
            for g in matrix["by_module"]
        ],
        "modules": modules,
        "actions": [{"action": a, "count": action_counts.get(a, 0)} for a in used_actions],
        "platforms": platforms,
        "role": role,
        "roles": list_role_templates(),
        "counters": counters,
    }
