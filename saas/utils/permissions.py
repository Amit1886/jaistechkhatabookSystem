from __future__ import annotations

from functools import wraps
from typing import Callable, Optional, Tuple

from django.core.exceptions import PermissionDenied

# ---------------------------------------------------------------------------
# Legacy ``permissions_json`` key spellings (Phase 1A / finding N1)
# ---------------------------------------------------------------------------
# ``permissions_json`` has always been written by several independent code paths
# that disagree on the key spelling:
#
#   * ``billing/views.py`` (sub-user toggles) and ``billing/hierarchy.py``
#     (billing role defaults) store DOTTED keys  -> ``portal.view_invoices``
#   * ``khataapp/views.py`` (field-agent toggles) stores BOTH spellings
#   * the ``enterprise_control`` seed commands store UNDERSCORED keys
#     -> ``web_access``, ``dashboard_view``
#
# The enforcement read path only ever canonicalized the *asked* key, so a
# dotted key in storage was invisible (an inert security control), while the
# same toggle in the field-agent UI did work.  These helpers give both the read
# and the display paths ONE definition of "which stored keys mean this
# permission key" without rewriting any stored data.
#
# Canonical form: dotted keys collapse to their underscored slug
# (``portal.view_invoices`` -> ``portal_view_invoices``).  That is the spelling
# used by ``saas.PermissionNode`` keys and by every APGS code path, so it is
# the natural canonical form.  ``feature.*`` keys are deliberately left alone:
# their dots separate the feature key from the ``feature`` prefix and are
# consumed by the subscription gate, not by the permission slug.

# Values that a legacy toggle may store for "granted".
LEGACY_PERMISSION_TRUTHY = frozenset({True, 1, "1", "true", "yes", "on"})

# Values that a legacy toggle may store for "explicitly denied".  An explicit
# ``False`` is NOT a missing key and must keep overriding role defaults.
LEGACY_PERMISSION_FALSY = frozenset({False, 0, "0", "false", "no", "off"})

# Sentinel returned when neither spelling of a key is present in the blob.
# Needed so an explicit ``False`` is never mistaken for "absent".
LEGACY_PERMISSION_MISSING = object()


def canonical_permission_key(key: str) -> str:
    """Return the canonical (underscored) spelling of a permission key."""
    k = (key or "").strip()
    if not k:
        return ""
    if k.startswith("feature.") or k.startswith("feature:"):
        return k
    return k.replace(".", "_")


def permission_key_spellings(key: str) -> Tuple[str, ...]:
    """
    Every spelling under which ``key`` may be stored, most specific first.

    The key exactly as asked comes first so that a caller asking in the
    spelling that a writer used always wins; the canonical underscore form is
    the compatibility fallback.  Feature keys have a single spelling.
    """
    k = (key or "").strip()
    if not k:
        return ()
    canonical = canonical_permission_key(k)
    if not canonical or canonical == k:
        return (k,)
    return (k, canonical)


def legacy_permission_value(blob: object, key: str) -> object:
    """
    Read ``key`` out of a legacy ``permissions_json`` overlay.

    Accepts the dotted and the underscored spelling of the same logical key in
    both directions, without modifying the stored blob:

    1. the key exactly as asked;
    2. the canonical underscored spelling;
    3. any *dotted* stored key that canonicalizes to the same canonical form
       (covers an underscore-spelled ask against a dotted-spelled blob).

    Step 3 is strictly additive: it only runs when steps 1 and 2 found nothing,
    so it can never change a decision that already resolved.  It is limited to
    dotted stored keys so overloaded non-permission entries
    (``allowed_ips``, ``blocked_ips``, ``require_trusted_device``,
    ``time_windows``, ``allowed_devices``) are never mistaken for toggles.

    Returns ``LEGACY_PERMISSION_MISSING`` when the key is absent, so callers can
    tell an explicit ``False`` from a missing key.
    """
    if not isinstance(blob, dict):
        return LEGACY_PERMISSION_MISSING

    for candidate in permission_key_spellings(key):
        if candidate in blob:
            return blob[candidate]

    canonical = canonical_permission_key(key)
    if not canonical:
        return LEGACY_PERMISSION_MISSING

    for stored, value in blob.items():
        if not isinstance(stored, str) or "." not in stored:
            continue
        if canonical_permission_key(stored) == canonical:
            return value

    return LEGACY_PERMISSION_MISSING


def user_has_permission(user, key: str) -> bool:
    """
    Unified permission check that works with the existing `accounts.User` model
    and the requested JSON-based RBAC extension.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return True

    # Preferred: JSON RBAC
    has_perm = getattr(user, "has_permission", None)
    if callable(has_perm):
        try:
            return bool(has_perm(key))
        except Exception:
            pass

    # Fallback: Django permissions/groups
    try:
        return user.has_perm(key) or user.groups.filter(name=key).exists()
    except Exception:
        return False


def require_permission(key: str, *, message: Optional[str] = None) -> Callable:
    """
    Decorator for Django views.

    Usage:
        @require_permission("create_order")
        def my_view(...):
            ...
    """

    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not user_has_permission(getattr(request, "user", None), key):
                raise PermissionDenied(message or f"Missing permission: {key}")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

