"""
PHASE 1 — LIVE DATA CONFLICT AUDIT (READ-ONLY).

This script performs a read-only audit of how many active users have
permissions_json entries that:
  A. conflict with APGS ALLOW   (JSON allows, APGS denies)
  B. conflict with APGS DENY    (JSON denies, APGS allows)
  C. agree with APGS
  D. have no corresponding PermissionNode
  E. correspond to inactive PermissionNodes
  F. users with non-empty permissions_json
  G. users with empty/null permissions_json

It also reports how many real users would LOSE/GAIN access if APGS
became authoritative, and the affected keys/user IDs/seller scope.

It NEVER writes to the database.  Results are saved to a JSON report file.
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import django

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.db.models import Q  # noqa: E402

from saas.models import (  # noqa: E402
    PermissionNode,
    RoleTemplate,
    RoleTemplatePermission,
    UserPermissionGraph,
    UserPermissionOverride,
)
from saas.utils.apgs import _normalize_key  # noqa: E402


User = get_user_model()


def _parse_permissions_json(blob):
    """Parse a permissions_json blob into (allow_keys, deny_keys) using the
    same semantics as saas.utils.apgs._extract_overrides."""
    allow: set[str] = set()
    deny: set[str] = set()
    if not blob or not isinstance(blob, dict):
        return allow, deny

    if isinstance(blob.get("allow"), (list, tuple, set)):
        allow |= {_normalize_key(str(x)) for x in blob.get("allow") if _normalize_key(str(x))}
    if isinstance(blob.get("deny"), (list, tuple, set)):
        deny |= {_normalize_key(str(x)) for x in blob.get("deny") if _normalize_key(str(x))}
    for k, v in blob.items():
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


def _compute_apgs_permset_raw(user, seller_id):
    """Compute the APGS allow/deny set WITHOUT using the cache.

    This replicates _build_permset_for_user's DB queries so the audit
    never writes cache entries that could affect a live system.
    """
    allow: set[str] = set()
    deny: set[str] = set()

    graphs = (
        UserPermissionGraph.objects.filter(user=user, is_active=True)
        .filter(Q(seller_id=seller_id) | Q(seller__isnull=True))
        .select_related("role")
        .order_by("-id")
    )

    role_ids: set[int] = {g.role_id for g in graphs if g.role_id}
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

    from saas.utils.apgs import _extract_overrides
    for g in graphs:
        a2, d2 = _extract_overrides(getattr(g, "overrides_json", None))
        allow |= a2
        deny |= d2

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

    # Single-level inheritance from parent
    inherit = graphs.filter(inherit_from_owner=True).exists()
    parent = getattr(user, "parent", None)
    if inherit and parent:
        p_allow, p_deny = _compute_apgs_permset_raw(parent, seller_id)
        allow |= p_allow
        deny |= p_deny

    allow -= deny
    return allow, deny


def _key_status(key):
    """Return (exists, is_active) for a permission key."""
    norm = _normalize_key(str(key))
    if not norm:
        return False, False
    try:
        node = PermissionNode.objects.get(key=norm)
        return True, node.is_active
    except PermissionNode.DoesNotExist:
        return False, False


def main():
    print("=" * 70)
    print("PHASE 1 — LIVE DATA CONFLICT AUDIT (READ-ONLY)")
    print("Database: _appdata/Billentra/db.sqlite3")
    print("=" * 70)

    # Clear cache to ensure we read fresh from DB (doesn't touch DB)
    cache.clear()

    # --- Collect all active users ---
    active_users = list(
        User.objects.filter(is_active=True)
        .select_related("seller")
        .only("id", "username", "email", "primary_role", "permissions_json", "seller_id")
    )
    total_active = len(active_users)
    print(f"\nTotal active users: {total_active}")

    # --- Categories ---
    conflicts_allow = []   # A: JSON allow, APGS deny
    conflicts_deny = []    # B: JSON deny, APGS allow
    agreement = []          # C: JSON and APGS agree
    no_node = []            # D: no corresponding PermissionNode
    inactive_node = []      # E: inactive PermissionNode
    users_nonempty = set()  # F: users with non-empty permissions_json
    users_empty = set()      # G: users with empty/null permissions_json

    affected_users = set()
    affected_keys = set()

    for user in active_users:
        blob = user.permissions_json or {}
        json_allow, json_deny = _parse_permissions_json(blob)

        if not json_allow and not json_deny:
            users_empty.add(user.id)
            continue

        users_nonempty.add(user.id)
        seller_id = getattr(user, "seller_id", None)

        # Compute APGS permset for this user (without cache)
        apgs_allow, apgs_deny = _compute_apgs_permset_raw(user, seller_id)

        # Build the set of all keys mentioned in permissions_json
        all_json_keys = json_allow | json_deny
        if not all_json_keys:
            continue

        for key in all_json_keys:
            exists, is_active = _key_status(key)
            json_is_allow = key in json_allow
            json_is_deny = key in json_deny
            apgs_is_allow = key in apgs_allow
            apgs_is_deny = key in apgs_deny

            seller_scope = seller_id if seller_id is not None else "global"
            entry = {
                "user_id": user.id,
                "permission_key": key,
                "json_allow": json_is_allow,
                "json_deny": json_is_deny,
                "apgs_allow": apgs_is_allow,
                "apgs_deny": apgs_is_deny,
                "seller_id": seller_id,
                "seller_scope": seller_scope,
            }

            if not exists:
                no_node.append(entry)
                affected_keys.add(key)
                affected_users.add(user.id)
            elif not is_active:
                inactive_node.append(entry)
                affected_keys.add(key)
                affected_users.add(user.id)
            elif json_is_allow and apgs_is_deny:
                conflicts_allow.append(entry)
                affected_keys.add(key)
                affected_users.add(user.id)
            elif json_is_deny and apgs_is_allow:
                conflicts_deny.append(entry)
                affected_keys.add(key)
                affected_users.add(user.id)
            elif (json_is_allow and apgs_is_allow) or (json_is_deny and apgs_is_deny):
                agreement.append(entry)

    # --- Summary ---
    print("\n" + "=" * 70)
    print("AUDIT RESULTS")
    print("=" * 70)

    print(f"\nF. Users with non-empty permissions_json: {len(users_nonempty)}")
    print(f"G. Users with empty/null permissions_json: {len(users_empty)}")
    print(f"   Total: {len(users_nonempty) + len(users_empty)} (should equal active users)")

    print(f"\nD. permissions_json entries with no corresponding PermissionNode: {len(no_node)}")
    if no_node:
        keys = sorted(set(e["permission_key"] for e in no_node))
        print(f"   Affected keys ({len(keys)}): {keys[:50]}")
        print(f"   Affected user IDs: {sorted(set(e['user_id'] for e in no_node))[:50]}")

    print(f"\nE. permissions_json entries for inactive PermissionNodes: {len(inactive_node)}")
    if inactive_node:
        keys = sorted(set(e["permission_key"] for e in inactive_node))
        print(f"   Affected keys ({len(keys)}): {keys[:50]}")
        print(f"   Affected user IDs: {sorted(set(e['user_id'] for e in inactive_node))[:50]}")

    print(f"\nA. permissions_json entries that conflict with APGS ALLOW (JSON allows, APGS denies): {len(conflicts_allow)}")
    if conflicts_allow:
        keys = sorted(set(e["permission_key"] for e in conflicts_allow))
        print(f"   Affected keys ({len(keys)}): {keys[:50]}")
        print(f"   Affected user IDs: {sorted(set(e['user_id'] for e in conflicts_allow))[:50]}")
        for e in conflicts_allow[:10]:
            print(f"     user={e['user_id']} key={e['permission_key']} seller={e['seller_scope']}")

    print(f"\nB. permissions_json entries that conflict with APGS DENY (JSON denies, APGS allows): {len(conflicts_deny)}")
    if conflicts_deny:
        keys = sorted(set(e["permission_key"] for e in conflicts_deny))
        print(f"   Affected keys ({len(keys)}): {keys[:50]}")
        print(f"   Affected user IDs: {sorted(set(e['user_id'] for e in conflicts_deny))[:50]}")
        for e in conflicts_deny[:10]:
            print(f"     user={e['user_id']} key={e['permission_key']} seller={e['seller_scope']}")

    print(f"\nC. permissions_json entries that agree with APGS: {len(agreement)}")

    # --- Impact analysis ---
    # How many users would LOSE access if APGS became authoritative?
    # (users whose permissions_json grant access that APGS doesn't)
    lose_access = set()
    gain_access = set()

    # Compute "APGS authoritative" decision for each conflict
    for entry in conflicts_allow:
        # JSON allows, APGS denies → if APGS became authoritative, user LOSES access
        lose_access.add(entry["user_id"])
    for entry in conflicts_deny:
        # JSON denies, APGS allows → if APGS became authoritative, user GAINS access
        gain_access.add(entry["user_id"])

    # Also check agreement mismatches for no-node and inactive-node keys
    for entry in no_node:
        if entry["json_allow"]:
            # JSON grants a key that doesn't exist in PermissionNode → would lose
            lose_access.add(entry["user_id"])
    for entry in inactive_node:
        if entry["json_allow"]:
            lose_access.add(entry["user_id"])

    unaffected = set()
    for user in active_users:
        if user.id not in affected_users:
            unaffected.add(user.id)

    print("\n" + "=" * 70)
    print("IMPACT ANALYSIS (if APGS became authoritative)")
    print("=" * 70)
    print(f"Users who would LOSE access: {len(lose_access)}")
    print(f"Users who would GAIN access:  {len(gain_access)}")
    print(f"Users unaffected:            {len(unaffected)}")
    print(f"Total permission keys involved in conflicts: {len(affected_keys)}")

    # --- Save report ---
    report = {
        "audit_timestamp": datetime.now(timezone.utc).isoformat(),
        "database": "_appdata/Billentra/db.sqlite3",
        "total_active_users": total_active,
        "summary": {
            "users_with_nonempty_permissions_json": len(users_nonempty),
            "users_with_empty_permissions_json": len(users_empty),
            "no_corresponding_permission_node": len(no_node),
            "inactive_permission_node": len(inactive_node),
            "conflict_json_allow_apgs_deny": len(conflicts_allow),
            "conflict_json_deny_apgs_allow": len(conflicts_deny),
            "agreement": len(agreement),
        },
        "impact_analysis": {
            "would_lose_access": sorted(lose_access),
            "would_gain_access": sorted(gain_access),
            "unaffected_count": len(unaffected),
            "affected_user_count": len(affected_users),
            "affected_permission_keys": sorted(affected_keys),
        },
        "conflict_allow_entries": conflicts_allow[:50],
        "conflict_deny_entries": conflicts_deny[:50],
        "no_node_entries": no_node[:50],
        "inactive_node_entries": inactive_node[:50],
    }

    report_path = os.path.join(BASE_DIR, "reports", "phase1_live_data_audit.json")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"\nFull report saved to: {report_path}")
    print("\n" + "=" * 70)
    print("AUDIT COMPLETE — No database modifications were made.")
    print("=" * 70)


if __name__ == "__main__":
    main()
