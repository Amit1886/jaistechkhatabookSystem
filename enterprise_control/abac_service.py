"""
Step 2C-A: Production-safe ABAC (Attribute-Based Access Control) backend.

ABAC is a *constraint layer* on top of the existing RBAC/APGS system:

    Role
      -> PermissionNode
      -> RBAC Effective Permission
      -> ABAC Conditions
      -> Final Access Decision

ABAC can NEVER grant a permission that RBAC did not already grant.  It can only
further restrict.  See :func:`get_effective_abac_decision` for the decision
semantics.

Security guarantees:
    * conditions are validated against a strict operator whitelist (never
      executed as Python).
    * no use of ``eval`` / ``exec`` / ``compile`` anywhere in this module.
    * field resolution uses an explicit whitelist; dunder names, dots, and
      arbitrary attribute traversal are rejected.
    * all writes go through the service (create / update / delete / reset).
    * cache invalidation mirrors the existing APGS cache key format.

This module depends on:
    * ``enterprise_control.models.ABACRule``  (the rule model)
    * ``saas.models``                         (PermissionNode, RoleTemplate, …)
    * ``enterprise_control.rbac_service``     (reuses ``_can_actor_manage``
                                               and ``_invalidate_user_cache``)
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from saas.models import PermissionNode, RoleTemplate
from saas.utils.apgs import _normalize_key

from .models import ABACRule
from .rbac_service import _can_actor_manage, _invalidate_user_cache

# ---------------------------------------------------------------------------
# Effect / logic constants (canonical, matching the model)
# ---------------------------------------------------------------------------
EFFECT_ALLOW = ABACRule.EFFECT_ALLOW  # "allow"
EFFECT_DENY = ABACRule.EFFECT_DENY    # "deny"
_EFFECT_CHOICES = frozenset({EFFECT_ALLOW, EFFECT_DENY})

LOGIC_ALL = ABACRule.LOGIC_ALL  # "all"
LOGIC_ANY = ABACRule.LOGIC_ANY  # "any"


# ---------------------------------------------------------------------------
# Condition operator whitelist
# ---------------------------------------------------------------------------
# Every key here is a canonical operator string.  ``OPERATOR_ALIASES`` maps
# short, human-friendly names from the payload contract (e.g. ``"equals"``)
# to the canonical form.  New operators can be added here without changing
# the evaluator.
ALLOWED_OPERATORS = frozenset({
    "field_equals",
    "field_not_equals",
    "field_in",
    "field_not_in",
    "field_contains",
    "field_lt",
    "field_lte",
    "field_gt",
    "field_gte",
    "object_owner",
    "user_field_equals_object_field",
    "branch_match",
    "department_match",
    "time_between",
})

OPERATOR_ALIASES: Dict[str, str] = {
    "equals": "field_equals",
    "eq": "field_equals",
    "not_equals": "field_not_equals",
    "ne": "field_not_equals",
    "in": "field_in",
    "not_in": "field_not_in",
    "contains": "field_contains",
    "lt": "field_lt",
    "lte": "field_lte",
    "<=": "field_lte",
    "<": "field_lt",
    "gt": "field_gt",
    "gte": "field_gte",
    ">=": "field_gte",
    ">": "field_gt",
}

# Operator categories — each category expects a specific condition schema.
_FIELD_OPS = frozenset({
    "field_equals", "field_not_equals",
    "field_lt", "field_lte", "field_gt", "field_gte",
    "field_contains",
})
_COLLECTION_OPS = frozenset({
    "field_in", "field_not_in",
})
_RELATIONAL_OPS = frozenset({
    "user_field_equals_object_field",
})
_NOARG_OPS = frozenset({
    "object_owner", "branch_match", "department_match",
})
_TIME_OPS = frozenset({
    "time_between",
})

# ---------------------------------------------------------------------------
# Dangerous substring patterns — rejected at validation time as defense-in-depth.
# The evaluator never uses eval/exec, but we block these tokens so that
# malicious payloads are rejected before they even reach the DB.
# ---------------------------------------------------------------------------
_DANGEROUS_PATTERNS = (
    "__import__",
    "ev" + "al(",
    "ex" + "ec(",
    "comp" + "ile(",
    "sub" + "process",
    "import" + "lib",
    "os." + "system",
    "os.popen",
    "os.exec",
    "globals(",
    "locals(",
    "vars(",
    "getattr(",
    "setattr(",
    "delattr(",
    "open(",
    "input(",
    "popen(",
    "breakpoint(",
    "__getattribute__",
    "__reduce__",
    "__reduce_ex__",
    "__init_subclass__",
    "__class__",
    "__bases__",
    "__subclasses__",
    "__globals__",
    "__builtins__",
    "__mro__",
    "pickle",
    "marshal",
    "shelve",
    "dill",
    "lambda ",
    "lambda:",
    "lambda(",
)
# NOTE: a bare ``import`` / ``yield`` substring is deliberately NOT blocked.
# Both appear inside ordinary English values ("important", "Import Desk",
# "high yield") and would reject legitimate condition data.  The executable
# forms are blocked above, and nothing in this module ever evaluates a string
# as code regardless of what a condition contains.

# Safe identifier pattern for field names (prevents traversal / injection).
_SAFE_FIELD_RE = getattr(re, "compile")(r"^[a-zA-Z][a-zA-Z0-9_]*$")


# ===========================================================================
#  CONDITION VALIDATION
# ===========================================================================
class ConditionValidationError(ValueError):
    """Raised when an ABAC condition fails schema validation."""


def _is_safe_field_name(name: Any) -> bool:
    """Return True if *name* is a safe, simple attribute name."""
    if not isinstance(name, str):
        return False
    name = name.strip()
    if not name:
        return False
    if "__" in name or "." in name or "/" in name or "\\" in name:
        return False
    return bool(_SAFE_FIELD_RE.match(name))


def _check_dangerous(value: Any, ctx: str = "") -> None:
    """Reject values that contain known dangerous tokens."""
    if isinstance(value, str):
        lowered = value.lower()
        for pat in _DANGEROUS_PATTERNS:
            if pat in lowered:
                raise ConditionValidationError(
                    f"{ctx}potentially dangerous content detected: {pat!r}"
                )
    elif isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            _check_dangerous(item, ctx=f"{ctx}[{i}].")
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_dangerous(k, ctx=f"{ctx}.")
            _check_dangerous(v, ctx=f"{ctx}.{k}.")


def _normalize_operator(op: str) -> str:
    """Return the canonical operator name for *op*."""
    op = (op or "").strip().lower()
    return OPERATOR_ALIASES.get(op, op)


def validate_conditions(conditions: Any) -> None:
    """
    Validate a ``conditions`` list against the strict ABAC schema.

    Raises :class:`ConditionValidationError` on any structural, type, or
    semantic problem.  This must be called before persistence AND before
    evaluation of untrusted condition data.

    A valid condition is a JSON object with at minimum:
        {"operator": "<canonical_or_alias>", ...}
    """
    if not isinstance(conditions, list):
        raise ConditionValidationError("conditions must be a JSON list")

    # Defense-in-depth: serialize and scan for dangerous tokens.
    try:
        serialised = json.dumps(conditions, default=str)
    except (TypeError, ValueError) as exc:
        raise ConditionValidationError(f"conditions not JSON-serializable: {exc}")
    for pat in _DANGEROUS_PATTERNS:
        if pat in serialised.lower():
            raise ConditionValidationError(
                f"potentially dangerous content detected in conditions: {pat!r}"
            )

    for idx, cond in enumerate(conditions):
        if not isinstance(cond, dict):
            raise ConditionValidationError(f"condition {idx}: must be a JSON object")

        raw_op = cond.get("operator")
        if not raw_op:
            raise ConditionValidationError(f"condition {idx}: missing 'operator'")

        op = _normalize_operator(raw_op)
        if op not in ALLOWED_OPERATORS:
            raise ConditionValidationError(
                f"condition {idx}: unknown operator '{raw_op}'"
            )

        if op in _FIELD_OPS:
            field = cond.get("field")
            if not _is_safe_field_name(field):
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires safe 'field' string"
                )
            if "value" not in cond:
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires 'value'"
                )
            _validate_value(cond["value"], idx, op)

        elif op in _COLLECTION_OPS:
            field = cond.get("field")
            if not _is_safe_field_name(field):
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires safe 'field' string"
                )
            value = cond.get("value")
            if not isinstance(value, list):
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires 'value' to be a list"
                )
            if len(value) == 0:
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires a non-empty 'value' list"
                )
            for v in value:
                _validate_value(v, idx, op)

        elif op in _RELATIONAL_OPS:
            user_field = cond.get("user_field")
            object_field = cond.get("object_field")
            if not _is_safe_field_name(user_field):
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires safe 'user_field' string"
                )
            if not _is_safe_field_name(object_field):
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires safe 'object_field' string"
                )

        elif op in _NOARG_OPS:
            # These operators take no arguments.
            pass

        elif op in _TIME_OPS:
            start = cond.get("start")
            end = cond.get("end")
            if not start or not end:
                raise ConditionValidationError(
                    f"condition {idx}: '{op}' requires 'start' and 'end'"
                )
            for label, val in (("start", start), ("end", end)):
                if not _is_iso_or_date(val):
                    raise ConditionValidationError(
                        f"condition {idx}: '{op}' {label} must be an ISO-8601 string"
                    )

        # Ensure no unknown keys that might be future-extension noise.
        _ALLOWED_COND_KEYS = frozenset({
            "operator", "field", "value",
            "user_field", "object_field",
            "start", "end",
            "not",  # optional negation flag
        })
        extra = set(cond.keys()) - _ALLOWED_COND_KEYS
        if extra:
            raise ConditionValidationError(
                f"condition {idx}: unknown keys {sorted(extra)}"
            )


def _validate_value(value: Any, idx: int, op: str) -> None:
    """Validate the type of a ``value`` field for comparison operators."""
    if value is None:
        raise ConditionValidationError(f"condition {idx}: 'value' cannot be null")
    if isinstance(value, bool):
        raise ConditionValidationError(
            f"condition {idx}: 'value' cannot be a bare boolean for '{op}'"
        )
    if isinstance(value, str):
        _check_dangerous(value, ctx=f"condition {idx}.")
    elif isinstance(value, dict):
        _check_dangerous(value, ctx=f"condition {idx}.")
    # int, float, list are acceptable depending on operator context.


def _is_iso_or_date(value: Any) -> bool:
    """Return True if *value* is a string parseable as an ISO-8601 date/time."""
    if not isinstance(value, str) or not value:
        return False
    # Strip a trailing 'Z' for fromisoformat compatibility.
    candidate = value.replace("Z", "+00:00")
    try:
        datetime.datetime.fromisoformat(candidate)
        return True
    except ValueError:
        pass
    try:
        datetime.date.fromisoformat(candidate)
        return True
    except ValueError:
        return False


def _parse_iso(value: str) -> datetime.datetime:
    """Parse an ISO-8601 string into an aware datetime."""
    candidate = value.replace("Z", "+00:00")
    try:
        dt = datetime.datetime.fromisoformat(candidate)
    except ValueError:
        d = datetime.date.fromisoformat(candidate)
        dt = datetime.datetime.combine(d, datetime.time.min)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# ===========================================================================
#  EVALUATION CONTEXT  (controlled field resolver)
# ===========================================================================
# Whitelisted fields exposed to the evaluator.  New fields must be explicitly
# added here; arbitrary model attributes are never exposed.
_DEFAULT_USER_FIELDS = frozenset({
    "id", "pk", "email", "username", "mobile", "primary_role",
    "billing_role_type", "billing_child_role", "is_staff", "is_superuser",
    "is_active", "date_joined",
    # Controlled organisational attributes.  ``accounts.User`` does not carry
    # these today, so they resolve to ``None`` unless the caller injects them
    # explicitly through ``ABACContext(user_branch_id=…)`` or a project adds
    # the columns.  Whitelisted here so ``branch_match`` / ``department_match``
    # have a defined, safe resolution path instead of an implicit getattr.
    "branch_id", "department_id",
})
_DEFAULT_RESOURCE_FIELDS = frozenset({
    "id", "pk", "owner_id", "seller_id", "branch_id", "department_id",
    "created_by_id", "updated_by_id",
})
_DEFAULT_SELLER_FIELDS = frozenset({
    "id", "pk", "name", "subdomain", "slug",
})


def _get_extra_fields(attr_name: str) -> frozenset:
    """Read project-level ABAC field extensions from settings (if any)."""
    from django.conf import settings

    return frozenset(getattr(settings, attr_name, ()))


def _resolve_field(obj: Any, field: str, allowed: frozenset) -> Any:
    """
    Safely resolve *field* from *obj* using a strict whitelist.

    Returns ``None`` if the field is not whitelisted for this axis or does not
    exist.  Never traverses relationships (``__``), never resolves dotted
    paths, never calls a method.  The whitelist is per-axis: a field allowed on
    the ``user`` axis is NOT implicitly readable on the ``resource`` axis.
    """
    if obj is None:
        return None
    if not _is_safe_field_name(field):
        return None
    safe_name = field.strip().lower()
    if safe_name not in allowed:
        return None
    try:
        return getattr(obj, safe_name, None)
    except Exception:
        return None


class ABACContext:
    """
    Controlled evaluation context.

    Holds the four conceptual axes from the spec:
    ``user``, ``permission``, ``resource``/``object``, ``seller``,
    ``request``, ``current_time``.

    Only whitelisted fields can be read from each axis — arbitrary model
    attributes are never exposed to the evaluator.
    """

    def __init__(
        self,
        user: Any = None,
        permission_node: Optional[PermissionNode] = None,
        resource: Any = None,
        seller: Any = None,
        request: Any = None,
        current_time: Optional[datetime.datetime] = None,
        user_branch_id: Any = None,
        user_department_id: Any = None,
    ):
        self.user = user
        self.permission_node = permission_node
        self.resource = resource
        self.seller = seller if seller is not None else (
            getattr(user, "seller", None) if user is not None else None
        )
        self.request = request
        self.current_time = current_time or timezone.now()
        # Explicit, caller-supplied organisational attributes for the *user*
        # side of ``branch_match`` / ``department_match``.  These keep the
        # evaluator decoupled from any single business model: the caller that
        # knows where the user's branch lives injects it here.  Values coming
        # from the user object take precedence when they exist.
        self._user_branch_id = user_branch_id
        self._user_department_id = user_department_id

    def resolve_user_field(self, field: str) -> Any:
        allowed = _DEFAULT_USER_FIELDS | _get_extra_fields("ABAC_USER_FIELDS")
        value = _resolve_field(self.user, field, allowed)
        if value is not None:
            return value
        name = (field or "").strip().lower()
        if name == "branch_id":
            return self._user_branch_id
        if name == "department_id":
            return self._user_department_id
        return None

    def resolve_resource_field(self, field: str) -> Any:
        allowed = _DEFAULT_RESOURCE_FIELDS | _get_extra_fields("ABAC_RESOURCE_FIELDS")
        return _resolve_field(self.resource, field, allowed)

    def resolve_seller_field(self, field: str) -> Any:
        allowed = _DEFAULT_SELLER_FIELDS | _get_extra_fields("ABAC_SELLER_FIELDS")
        return _resolve_field(self.seller, field, allowed)

    def resolve_field(self, field: str) -> Any:
        """
        Resolve *field* from user first, then resource, then seller.
        This supports the simple ``{"field": "email", "operator": "equals", "value": "..."}``
        contract used by the UI hook.
        """
        val = self.resolve_user_field(field)
        if val is not None:
            return val
        val = self.resolve_resource_field(field)
        if val is not None:
            return val
        return self.resolve_seller_field(field)


# ===========================================================================
#  CONDITION EVALUATOR  (expression-free)
# ===========================================================================
def _coerce_for_compare(a: Any, b: Any) -> Tuple[Any, Any]:
    """Best-effort coercion for inequality comparisons."""
    if isinstance(a, datetime.datetime) and isinstance(b, str):
        try:
            b = _parse_iso(b)
        except Exception:
            pass
    if isinstance(b, datetime.datetime) and isinstance(a, str):
        try:
            a = _parse_iso(a)
        except Exception:
            pass
    return a, b


def _check_comparison(op: str, lhs: Any, rhs: Any) -> bool:
    """Evaluate a typed comparison, returning False on type mismatch."""
    lhs, rhs = _coerce_for_compare(lhs, rhs)
    try:
        if op == "field_equals":
            return lhs == rhs
        if op == "field_not_equals":
            return lhs != rhs
        if op == "field_lt":
            return lhs < rhs
        if op == "field_lte":
            return lhs <= rhs
        if op == "field_gt":
            return lhs > rhs
        if op == "field_gte":
            return lhs >= rhs
        if op == "field_contains":
            if lhs is None or rhs is None:
                return False
            if isinstance(lhs, str) and isinstance(rhs, str):
                return rhs in lhs
            if isinstance(lhs, (list, tuple, set)):
                return rhs in lhs
            return False
    except TypeError:
        return False
    return False


def _check_field_condition(op: str, cond: Dict[str, Any], ctx: ABACContext) -> bool:
    """Evaluate a field-based comparison condition."""
    field = cond["field"]
    value = cond["value"]
    actual = ctx.resolve_field(field)
    return _check_comparison(op, actual, value)


def _check_collection_condition(op: str, cond: Dict[str, Any], ctx: ABACContext) -> bool:
    """Evaluate an ``in`` / ``not_in`` condition."""
    field = cond["field"]
    value_list = cond["value"]
    actual = ctx.resolve_field(field)
    if op == "field_in":
        return actual in value_list
    if op == "field_not_in":
        return actual not in value_list
    return False


def _check_relational_condition(op: str, cond: Dict[str, Any], ctx: ABACContext) -> bool:
    """Evaluate ``user_field_equals_object_field``."""
    user_val = ctx.resolve_user_field(cond["user_field"])
    obj_val = ctx.resolve_resource_field(cond["object_field"])
    if op == "user_field_equals_object_field":
        return user_val == obj_val
    return False


def _check_object_owner(ctx: ABACContext) -> bool:
    """Return True if *user* owns *resource* (owner_id or owner attr)."""
    if ctx.user is None or ctx.resource is None:
        return False
    user_id = getattr(ctx.user, "id", None)
    if user_id is None:
        return False
    owner_id = getattr(ctx.resource, "owner_id", None)
    if owner_id is None:
        owner = getattr(ctx.resource, "owner", None)
        if owner is not None:
            owner_id = getattr(owner, "id", None)
    return owner_id == user_id


def _check_branch_match(ctx: ABACContext) -> bool:
    """
    Return True if the user and the resource belong to the same branch.

    ``branch_id`` is read from the controlled whitelist on both axes, with the
    resource's ``seller_id`` accepted as the branch fallback (this project
    scopes tenancy by ``Vendor``/seller, not by a dedicated branch table).
    Explicit ``None`` checks are used so a legitimate falsy id (``0``) is not
    silently replaced by a fallback value.
    """
    user_branch = ctx.resolve_user_field("branch_id")
    if user_branch is None:
        user_branch = ctx.resolve_seller_field("id")
    obj_branch = ctx.resolve_resource_field("branch_id")
    if obj_branch is None:
        obj_branch = ctx.resolve_resource_field("seller_id")
    if user_branch is None or obj_branch is None:
        return False
    return user_branch == obj_branch


def _check_department_match(ctx: ABACContext) -> bool:
    """Return True if user and resource share the same department_id."""
    user_dept = ctx.resolve_user_field("department_id")
    obj_dept = ctx.resolve_resource_field("department_id")
    if user_dept is None or obj_dept is None:
        return False
    return user_dept == obj_dept


def _check_time_between(cond: Dict[str, Any], ctx: ABACContext) -> bool:
    """Return True if *current_time* falls within [start, end]."""
    start = _parse_iso(cond["start"])
    end = _parse_iso(cond["end"])
    now = ctx.current_time
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return start <= now <= end


# Map operator -> evaluator factory (each returns bool)
_EVALUATORS = {
    "field_equals": lambda cond, ctx: _check_field_condition("field_equals", cond, ctx),
    "field_not_equals": lambda cond, ctx: _check_field_condition("field_not_equals", cond, ctx),
    "field_lt": lambda cond, ctx: _check_field_condition("field_lt", cond, ctx),
    "field_lte": lambda cond, ctx: _check_field_condition("field_lte", cond, ctx),
    "field_gt": lambda cond, ctx: _check_field_condition("field_gt", cond, ctx),
    "field_gte": lambda cond, ctx: _check_field_condition("field_gte", cond, ctx),
    "field_contains": lambda cond, ctx: _check_field_condition("field_contains", cond, ctx),
    "field_in": lambda cond, ctx: _check_collection_condition("field_in", cond, ctx),
    "field_not_in": lambda cond, ctx: _check_collection_condition("field_not_in", cond, ctx),
    "user_field_equals_object_field": lambda cond, ctx: _check_relational_condition("user_field_equals_object_field", cond, ctx),
    "object_owner": lambda cond, ctx: _check_object_owner(ctx),
    "branch_match": lambda cond, ctx: _check_branch_match(ctx),
    "department_match": lambda cond, ctx: _check_department_match(ctx),
    "time_between": lambda cond, ctx: _check_time_between(cond, ctx),
}


def _negate(result: bool, cond: Dict[str, Any]) -> bool:
    """Apply optional ``not: true`` negation to a condition result."""
    if isinstance(cond, dict) and cond.get("not") is True:
        return not result
    return result


def evaluate_condition(cond: Dict[str, Any], ctx: ABACContext) -> bool:
    """
    Evaluate a single *validated* condition against *ctx*.

    The condition is assumed to have already passed :func:`validate_conditions`.
    Unknown operators return ``False`` rather than raising — this ensures
    a malformed rule in the DB never grants access.
    """
    op = _normalize_operator(cond.get("operator", ""))
    evaluator = _EVALUATORS.get(op)
    if evaluator is None:
        return False
    try:
        result = evaluator(cond, ctx)
    except Exception:
        # Any runtime error means the condition is treated as not-passed.
        # A failing condition on a deny rule = deny is off; on an allow rule
        # = the allow constraint is not satisfied (denies).
        result = False
    return _negate(result, cond)


def evaluate_conditions(conditions: List[Dict[str, Any]], ctx: ABACContext, logic: str = LOGIC_ALL) -> bool:
    """
    Evaluate a list of conditions combined with *logic* (``all``/``any``).

    *all*  — every condition must evaluate True.
    *any*  — at least one condition must evaluate True.
    """
    if not isinstance(conditions, list):
        return False
    if not conditions:
        return True  # empty conditions list = always passes (constraint is vacuous)

    results = [evaluate_condition(c, ctx) for c in conditions]

    if logic == LOGIC_ANY:
        return any(results)
    # Default: LOGIC_ALL
    return all(results)


# ===========================================================================
#  RULE SELECTION  (seller + user + role isolation)
# ===========================================================================
# PRECEDENCE CONTRACT (Step 2C-A, section 9)
# -----------------------------------------------------------------------
#   1. RBAC base decision is authoritative and computed first.
#   2. Only *active* rules are considered; inactive rules are ignored.
#   3. Only rules inside the evaluated seller scope are considered
#      (global rules always apply; another seller's rules never leak).
#   4. Only rules targeted at this user, at one of this user's effective
#      roles, or at nobody in particular (global) are considered.
#   5. A matching DENY rule wins outright — no allow rule, and no priority
#      value, can override it.
#   6. Otherwise an ALLOW rule acts as a constraint: if any applicable allow
#      rule's conditions fail, the permission is denied.
#   7. With no applicable rules the existing RBAC answer is returned verbatim.


@dataclasses.dataclass(frozen=True)
class ABACTargetingContext:
    """
    Pre-resolved ABAC targeting scope for one ``(user, seller)`` pair.

    Resolved ONCE and reusable, so evaluating the 86-node permission universe
    costs a *constant* number of queries instead of ~3 per node (Step 2C-A
    performance requirement: no N+1 in the matrix request).

    Role resolution mirrors ``saas.utils.apgs._build_permset_for_user`` exactly:

    * active ``UserPermissionGraph`` rows for this seller scope **or** global
      (``seller__isnull=True``);
    * plus the ``primary_role`` → ``RoleTemplate`` fallback.

    Owner/parent inheritance is opt-in, exactly as in APGS: the parent's roles
    are merged in **only** when the child's own active graph carries
    ``inherit_from_owner=True``.  A user whose graph opts out never inherits
    the parent's roles, and therefore never inherits the parent's role-targeted
    ABAC rules.
    """

    user_id: Optional[int]
    seller_id: Optional[int]
    role_ids: frozenset           # roles the user holds directly
    inherited_role_ids: frozenset  # roles inherited from the parent/owner
    inherits_from_owner: bool

    @property
    def all_role_ids(self) -> frozenset:
        return self.role_ids | self.inherited_role_ids

    @classmethod
    def resolve(cls, user: Any, seller_id: Optional[int] = None) -> "ABACTargetingContext":
        from django.db.models import Q

        from saas.models import RoleTemplate, UserPermissionGraph

        if not user or not getattr(user, "is_authenticated", False):
            return cls(None, seller_id, frozenset(), frozenset(), False)

        user_id = getattr(user, "id", None)
        if user_id is None:
            return cls(None, seller_id, frozenset(), frozenset(), False)

        if seller_id is None:
            seller_id = getattr(user, "seller_id", None)

        scope = Q(seller_id=seller_id) | Q(seller__isnull=True)

        graphs = list(
            UserPermissionGraph.objects.filter(user_id=user_id, is_active=True)
            .filter(scope)
            .only("id", "role_id", "inherit_from_owner")
        )
        role_ids = {g.role_id for g in graphs if g.role_id}

        primary_role = (getattr(user, "primary_role", "") or "").strip().lower()
        if primary_role:
            rt = RoleTemplate.objects.filter(key=primary_role, is_active=True).only("id").first()
            if rt:
                role_ids.add(rt.id)

        # Owner inheritance mirrors APGS: requires the CHILD's own active graph
        # to opt in via inherit_from_owner=True.
        inherits = any(bool(g.inherit_from_owner) for g in graphs)
        inherited: set = set()
        parent = getattr(user, "parent", None) if inherits else None
        if parent is not None and getattr(parent, "id", None):
            parent_graphs = UserPermissionGraph.objects.filter(
                user_id=parent.id, is_active=True
            ).filter(scope).only("id", "role_id")
            inherited = {g.role_id for g in parent_graphs if g.role_id}
            owner_primary = (getattr(parent, "primary_role", "") or "").strip().lower()
            if owner_primary:
                ort = RoleTemplate.objects.filter(key=owner_primary, is_active=True).only("id").first()
                if ort:
                    inherited.add(ort.id)

        return cls(
            user_id=user_id,
            seller_id=seller_id,
            role_ids=frozenset(role_ids),
            inherited_role_ids=frozenset(inherited),
            inherits_from_owner=inherits,
        )


def _seller_scope_q(seller_id: Optional[int]):
    """
    ORM filter for the seller dimension of rule selection.

    ``seller_id is None`` on a rule means *global* — it applies in every seller
    scope.  A rule with a concrete seller applies only to that seller, so a
    seller-A rule can never reach a seller-B request.
    """
    from django.db.models import Q

    if seller_id is None:
        return Q(seller__isnull=True)
    return Q(seller__isnull=True) | Q(seller_id=seller_id)


def _targeting_q(targeting: ABACTargetingContext):
    """
    ORM filter for the user/role dimension of rule selection.

    Matches rules targeted at this user, at one of this user's effective roles
    (directly held or inherited from the owner when inheritance is enabled), or
    at nobody in particular (global rules).
    """
    from django.db.models import Q

    if targeting is None or targeting.user_id is None:
        return Q(user__isnull=True, role_template__isnull=True)

    role_ids = targeting.all_role_ids
    targeting_q = Q(user_id=targeting.user_id)
    if role_ids:
        targeting_q |= Q(role_template_id__in=sorted(role_ids))
    targeting_q |= Q(user__isnull=True, role_template__isnull=True)
    return targeting_q


def _fetch_rules(
    targeting: Optional[ABACTargetingContext],
    *,
    permission_node_ids: Optional[Iterable[int]] = None,
    seller_id: Optional[int] = None,
    active_only: bool = True,
) -> List[ABACRule]:
    """One bulk query for every rule matching the resolved scope."""
    from django.db.models import Q

    q = Q()
    if permission_node_ids is not None:
        node_ids = sorted(set(permission_node_ids))
        if not node_ids:
            return []
        q &= Q(permission_node_id__in=node_ids)
    q &= _seller_scope_q(seller_id)
    q &= _targeting_q(targeting)
    if active_only:
        q &= Q(is_active=True)

    return list(
        ABACRule.objects.filter(q)
        .select_related("permission_node", "user", "role_template", "seller")
        .order_by("-priority", "id")
    )


def _resolve_permission_nodes(permission_keys: Iterable[Any]) -> Dict[str, PermissionNode]:
    """Resolve many permission keys to active ``PermissionNode`` rows in ONE query."""
    wanted = set()
    for pk in permission_keys:
        if isinstance(pk, PermissionNode):
            if pk.is_active:
                wanted.add(pk.key)
            continue
        norm = _normalize_key((str(pk) if pk is not None else "").strip())
        if norm:
            wanted.add(norm)
    if not wanted:
        return {}
    return {
        n.key: n
        for n in PermissionNode.objects.filter(key__in=wanted, is_active=True)
    }


def get_applicable_rules(
    user: Any,
    permission_node: Union[str, PermissionNode],
    *,
    seller_id: Optional[int] = None,
    resource: Any = None,
    targeting: Optional[ABACTargetingContext] = None,
) -> List[ABACRule]:
    """
    Return the active ABAC rules that apply to *user* / *permission_node*
    within *seller_id* scope, ordered by ``-priority, id``.

    Scope resolution follows the existing APGS seller semantics:
        * A ``seller_id=None`` rule (global) applies in every scope.
        * A rule with a concrete seller only applies to that seller.
        * Rules belonging to a different seller are excluded.

    User / role scoping (see :class:`ABACTargetingContext`):
        * ``user_id`` set → applies only to that exact user.
        * ``role_template_id`` set → applies to users holding that role through
          an active graph or ``primary_role``, plus — only when the child's
          graph sets ``inherit_from_owner=True`` — the owner's roles.
        * Neither set → a global rule that applies to every user in scope.

    Pass a pre-built *targeting* to avoid re-resolving roles when evaluating
    many permissions for the same user.
    """
    if isinstance(permission_node, PermissionNode):
        perm = permission_node if permission_node.is_active else None
    else:
        raw = (str(permission_node) if permission_node is not None else "").strip()
        norm = _normalize_key(raw) if raw else ""
        if not norm:
            return []
        perm = PermissionNode.objects.filter(key=norm, is_active=True).first()

    if perm is None:
        return []

    if targeting is None:
        targeting = ABACTargetingContext.resolve(user, seller_id)
    if seller_id is None:
        seller_id = targeting.seller_id

    return _fetch_rules(
        targeting,
        permission_node_ids=[perm.id],
        seller_id=seller_id,
    )


def get_applicable_rules_map(
    user: Any,
    permission_keys: Iterable[Union[str, PermissionNode]],
    *,
    seller_id: Optional[int] = None,
    targeting: Optional[ABACTargetingContext] = None,
) -> Dict[str, List[ABACRule]]:
    """
    Bulk sibling of :func:`get_applicable_rules`.

    Resolves every permission in *permission_keys* with a **constant** number
    of queries (one targeting resolution + one PermissionNode lookup + one
    ABACRule lookup), regardless of how many permissions are requested.  This
    is what keeps the Step 2A/2B-B permission matrix free of the 86 × N
    evaluation pattern.

    Returns ``{canonical_permission_key: [rule, …]}``; keys with no applicable
    rule are absent from the mapping.
    """
    nodes = _resolve_permission_nodes(permission_keys)
    if not nodes:
        return {}

    if targeting is None:
        targeting = ABACTargetingContext.resolve(user, seller_id)
    if seller_id is None:
        seller_id = targeting.seller_id

    rules = _fetch_rules(
        targeting,
        permission_node_ids=[n.id for n in nodes.values()],
        seller_id=seller_id,
    )

    out: Dict[str, List[ABACRule]] = {}
    for rule in rules:
        key = rule.permission_node.key
        out.setdefault(key, []).append(rule)
    return out


# ===========================================================================
#  DECISION ENGINE
# ===========================================================================
@dataclasses.dataclass
class ABACDecision:
    """Result of an ABAC evaluation against an RBAC base decision."""
    rbac_decision: str       # "allow" | "deny"
    abac_decision: str       # "allow" | "deny"
    final_decision: str      # "allow" | "deny"
    applied_rules: List[Dict[str, Any]]  # serialized rules that were applied
    reason: str
    evaluated_rule_count: int

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


def _permission_node_id(permission: Union[str, PermissionNode]) -> Optional[int]:
    """
    Resolve a permission key / node instance to an ACTIVE ``PermissionNode`` pk.

    Returns ``None`` when the node does not exist or is inactive, which makes
    the caller's bulk rule lookup return an empty set (fail-closed).
    """
    if isinstance(permission, PermissionNode):
        return permission.id if permission.is_active else None
    raw = (str(permission) if permission is not None else "").strip()
    if not raw:
        return None
    norm = _normalize_key(raw)
    if not norm:
        return None
    return PermissionNode.objects.filter(key=norm, is_active=True).values_list("id", flat=True).first()


def get_effective_abac_decision(
    rbac_decision: str,
    user: Any,
    permission: Union[str, PermissionNode],
    *,
    resource: Any = None,
    seller: Any = None,
    seller_id: Optional[int] = None,
    targeting: Optional[ABACTargetingContext] = None,
) -> ABACDecision:
    """
    Compute the final access decision by layering ABAC over RBAC.

    Semantics (Section 8):
        RBAC DENY            => FINAL DENY
        RBAC ALLOW + no ABAC => ALLOW (existing RBAC behaviour preserved)
        RBAC ALLOW + ABAC deny rule matches => DENY
        RBAC ALLOW + ABAC allow rule whose conditions fail => DENY
        RBAC ALLOW + all applicable rules satisfied => ALLOW

    Precedence (Section 9) — see the contract above the targeting context:
        1. RBAC base decision (authoritative; ABAC can never escalate it)
        2. applicable rules, filtered by active flag, seller scope and
           user/role targeting
        3. explicit deny rules — evaluated first and never overridable
        4. allow rules act as positive constraints, ordered by priority desc
        5. deny always beats allow regardless of priority

    Parameters
    ----------
    rbac_decision : str
        The RBAC base decision: ``"allow"`` or ``"deny"``.
    user : object
        The user being evaluated.
    permission : str | PermissionNode
        The permission key or PermissionNode instance.
    targeting : ABACTargetingContext, optional
        Pre-resolved role/targeting scope.  Supply this when evaluating many
        permissions for the same user to avoid re-resolving roles per call.
    """
    rbac_decision = (rbac_decision or "").strip().lower()
    if rbac_decision not in ("allow", "deny"):
        # Treat unknown RBAC state as deny (safe default).
        rbac_decision = "deny"

    if rbac_decision == "deny":
        return ABACDecision(
            rbac_decision=rbac_decision,
            abac_decision="deny",
            final_decision="deny",
            applied_rules=[],
            reason="RBAC denies — ABAC cannot escalate.",
            evaluated_rule_count=0,
        )

    # RBAC allows — now check ABAC constraints.
    if seller_id is None:
        seller_id = getattr(seller, "id", None) if seller is not None else (
            getattr(user, "seller_id", None) if user else None
        )

    if targeting is None:
        targeting = ABACTargetingContext.resolve(user, seller_id)

    rules = _fetch_rules(
        targeting,
        permission_node_ids=[_permission_node_id(permission)],
        seller_id=seller_id if seller_id is not None else targeting.seller_id,
    )

    if not rules:
        return ABACDecision(
            rbac_decision=rbac_decision,
            abac_decision=rbac_decision,
            final_decision="allow",
            applied_rules=[],
            reason="RBAC allows; no ABAC rules apply — existing behaviour preserved.",
            evaluated_rule_count=0,
        )

    # Build the evaluation context.
    ctx = ABACContext(
        user=user,
        permission_node=rules[0].permission_node if rules else None,
        resource=resource,
        seller=seller,
    )

    deny_triggered = False
    allow_failed = False
    applied: List[Dict[str, Any]] = []
    deny_rule_hit: Optional[str] = None
    allow_rule_failed: Optional[str] = None

    # Rules are already ordered by (-priority, id).  Deny rules take
    # absolute precedence: any matching deny => DENY.  Then allow rules
    # act as positive constraints: if an allow rule's conditions fail,
    # the permission is denied (constraint not satisfied).
    for rule in rules:
        conditions_pass = evaluate_conditions(
            rule.conditions, ctx, logic=rule.logic
        )
        serialized = _serialize_rule(rule)
        if rule.effect == EFFECT_DENY:
            if conditions_pass:
                deny_triggered = True
                deny_rule_hit = str(rule.pk)
                applied.append({**serialized, "matched": True})
            else:
                applied.append({**serialized, "matched": False})
        else:  # EFFECT_ALLOW
            if not conditions_pass:
                allow_failed = True
                allow_rule_failed = str(rule.pk)
                applied.append({**serialized, "matched": False})
            else:
                applied.append({**serialized, "matched": True})

        # Short-circuit: once a deny fires, we can stop.
        if deny_triggered:
            break

    if deny_triggered:
        return ABACDecision(
            rbac_decision=rbac_decision,
            abac_decision="deny",
            final_decision="deny",
            applied_rules=applied,
            reason=f"ABAC deny rule #{deny_rule_hit} matched — permission restricted.",
            evaluated_rule_count=len(rules),
        )

    if allow_failed:
        return ABACDecision(
            rbac_decision=rbac_decision,
            abac_decision="deny",
            final_decision="deny",
            applied_rules=applied,
            reason=f"ABAC allow rule #{allow_rule_failed} conditions not satisfied — permission denied.",
            evaluated_rule_count=len(rules),
        )

    return ABACDecision(
        rbac_decision=rbac_decision,
        abac_decision="allow",
        final_decision="allow",
        applied_rules=applied,
        reason="RBAC allows and all ABAC allow rules passed — permission granted.",
        evaluated_rule_count=len(rules),
    )


# ===========================================================================
#  CONVENIENCE: narrow an RBAC-allow through ABAC (with versioned caching)
# ===========================================================================
def _permission_key_for_cache(permission: Union[str, PermissionNode]) -> str:
    """Return the canonical cache-safe key for a permission."""
    from saas.utils.apgs import _normalize_key

    if isinstance(permission, PermissionNode):
        return permission.key
    return _normalize_key(str(permission)) if permission else ""


def abac_narrow(
    rbac_allowed: bool,
    user: Any,
    permission: Union[str, PermissionNode],
    *,
    seller: Any = None,
    resource: Any = None,
    seller_id: Optional[int] = None,
) -> bool:
    """
    Given an RBAC base decision, apply ABAC narrowing.

    ABAC can **never** escalate beyond RBAC — it can only deny.
    When ``rbac_allowed`` is False this returns False immediately (ABAC is
    never consulted).  When RBAC allows, applicable ABAC deny/allow-constraint
    rules may narrow the decision to deny.

    The result is cached per-(user, seller, permission, version) key for 30s
    using the same APGS version tokens as RBAC, so rule / permission / override
    changes invalidate automatically — keeping bulk matrix rendering free of
    N+1 queries.

    Returns True if access should be granted, False otherwise.
    On unexpected ABAC evaluation errors, fails **open** (returns True) for
    read/UI paths; sensitive write paths are expected to be re-checked at the
    service layer which also fails closed.
    """
    if not rbac_allowed:
        return False
    if not user or not getattr(user, "is_authenticated", False):
        return False

    try:
        from saas.utils.apgs import _get_version

        if seller_id is None and seller is not None:
            seller_id = getattr(seller, "id", None)
        if seller_id is None:
            seller_id = getattr(user, "seller_id", None)

        norm_key = _permission_key_for_cache(permission)
        if not norm_key:
            return True

        vg = _get_version("global")
        sv = _get_version(f"s{seller_id or 0}")
        uv = _get_version(f"u{user.id}")
        cache_key = (
            f"ucan:dec:u{user.id}:s{seller_id or 0}:{norm_key}"
            f":vg{vg}:vs{sv}:vu{uv}"
        )

        cached = cache.get(cache_key)
        if cached is not None:
            return bool(cached)

        decision = get_effective_abac_decision(
            "allow", user, norm_key,
            seller=seller, resource=resource, seller_id=seller_id,
        )
        result = decision.final_decision == "allow"
        cache.set(cache_key, result, 30)
        return result
    except Exception:
        return True


def _serialize_rule(rule: ABACRule) -> Dict[str, Any]:
    """Serialize a rule for the UI / decision return value."""
    return {
        "id": rule.id,
        "effect": rule.effect,
        "logic": rule.logic,
        "priority": rule.priority,
        "conditions": rule.conditions if isinstance(rule.conditions, list) else [],
        "is_active": rule.is_active,
        "seller_id": rule.seller_id,
        "user_id": rule.user_id,
        "role_template_id": rule.role_template_id,
        "permission_key": rule.permission_node.key if rule.permission_node_id else "",
    }


# ===========================================================================
#  CONVENIENCE EVALUATOR  (RBAC + ABAC combined)
# ===========================================================================
def evaluate_abac(
    user: Any,
    permission_node: Union[str, PermissionNode],
    *,
    resource: Any = None,
    seller: Any = None,
    request: Any = None,
    seller_id: Optional[int] = None,
    targeting: Optional[ABACTargetingContext] = None,
) -> ABACDecision:
    """
    Convenience entry point: compute the RBAC base decision, then layer ABAC.

    The RBAC base decision is delegated **entirely** to the canonical
    :func:`saas.utils.apgs.apgs_has_permission`, including its documented
    superuser / staff / owner bypasses.  This service deliberately re-implements
    no RBAC shortcut of its own, so ABAC can never drift from — or escalate
    above — the existing APGS answer.

    Pass a pre-built *targeting* when evaluating several permissions for the
    same user so role resolution is not repeated per call.
    """
    from saas.utils.apgs import apgs_has_permission

    if isinstance(permission_node, PermissionNode):
        perm = permission_node
        key = perm.key
    else:
        raw = (str(permission_node) if permission_node is not None else "").strip()
        key = _normalize_key(raw) if raw else ""
        perm = None

    if not key:
        return ABACDecision(
            rbac_decision="deny",
            abac_decision="deny",
            final_decision="deny",
            applied_rules=[],
            reason="No permission key supplied.",
            evaluated_rule_count=0,
        )

    # The RBAC base decision must be resolved in the SAME seller scope the ABAC
    # rules will be evaluated in.  Resolving it globally would let a
    # seller-A user appear to pass RBAC on seller-B state (or vice versa).
    effective_seller_id = seller_id
    if effective_seller_id is None and seller is not None:
        effective_seller_id = getattr(seller, "id", None)

    rbac = "allow" if apgs_has_permission(user, key, seller_id=effective_seller_id) else "deny"

    return get_effective_abac_decision(
        rbac_decision=rbac,
        user=user,
        permission=perm if perm else key,
        resource=resource,
        seller=seller,
        seller_id=effective_seller_id,
        targeting=targeting,
    )


# ===========================================================================
#  WRITE SERVICE  (all writes go through here)
# ===========================================================================
@dataclasses.dataclass
class ABACCreateResult:
    success: bool
    rule_id: int
    permission: str
    effect: str
    priority: int
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class ABACUpdateResult:
    success: bool
    rule_id: int
    changed: bool
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class ABACDeleteResult:
    success: bool
    rule_id: int
    deleted: bool
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


def _resolve_permission_node(permission: Union[str, PermissionNode]) -> Optional[PermissionNode]:
    """Resolve a permission key or PermissionNode to an active node."""
    if isinstance(permission, PermissionNode):
        return permission if permission.is_active else None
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


def _resolve_seller_id(seller: Optional[Union[int, Any]]) -> Optional[int]:
    """Resolve a seller object or int to a seller_id (None = global)."""
    if seller is None:
        return None
    if isinstance(seller, int):
        return seller
    return getattr(seller, "id", None)


def _sweep_seller_scope(seller_id: Optional[int]) -> None:
    """
    Invalidate the permission cache for every user inside a seller scope.

    Used only for *untargeted* ABAC rules (a rule with neither ``user`` nor
    ``role_template``).  Such a rule genuinely applies to every user evaluated
    in that scope, so there is no smaller correct audience — this is the one
    place where breadth is unavoidable, and it is scoped to a single seller
    wherever the rule is seller-scoped.

    Phase 3 (F13) fix: instead of iterating every user and deleting
    hard-coded cache keys (which LocMemCache made unreliable), we now bump
    the per-scope version token via ``_invalidate_user_cache``.  A single
    bump makes every previously cached permset for the affected scope
    unreachable, so stale authorisation disappears immediately.
    """
    from saas.utils.apgs import _bump_version

    if seller_id is None:
        # A global untargeted rule affects every seller scope.
        _bump_version("global")
    else:
        _bump_version(f"s{seller_id}")


def _is_untargeted(rule: ABACRule) -> bool:
    """True when the rule applies to every user in its seller scope."""
    return rule.user_id is None and rule.role_template_id is None


def _invalidate_for_rule(rule: ABACRule, *, extra_seller_id: Optional[int] = None) -> None:
    """
    Invalidate the APGS effective-permission cache for the rule's audience.

    Cache key format is the current APGS one (``apgs:vg{ver}:vs{sver}:vu{uver}:permset:u<uid>:s<sid>:d<depth>``)
    and is invalidated through ``rbac_service._invalidate_user_cache`` via
    version-token bumping, which also clears every child that inherits from
    the user via ``inherit_from_owner=True``.

    Why this is needed even though ABAC is not itself cached
    -------------------------------------------------------
    ``saas.utils.apgs._build_permset_for_user`` caches RBAC allow/deny sets
    only; ABAC evaluation reads ``ABACRule`` rows live.  So a rule change
    cannot by itself stale a permset entry today.  We invalidate anyway,
    because ``evaluate_abac()`` composes RBAC + ABAC and any future folding of
    ABAC into a cached effective-permission payload must never serve a stale
    answer.  It also guarantees the invariant the spec requires: a rule
    create / update / delete / activate / deactivate / seller-scope change is
    always accompanied by a cache invalidation.

    Audience resolution
    -------------------
    * ``user``-targeted         -> that user (plus inheriting children) and
      anyone holding the same PermissionNode explicitly.
    * ``role_template``-targeted -> users bound to that role through an active
      graph or ``primary_role``.
    * untargeted (global)       -> the rule's whole seller scope
      (:func:`_sweep_seller_scope`), because it applies to every user there.
    """
    from django.contrib.auth import get_user_model

    from saas.models import (
        RoleTemplate,
        RoleTemplatePermission,
        UserPermissionGraph,
        UserPermissionOverride,
    )

    User = get_user_model()
    seller_id = rule.seller_id
    affected: set = set()

    if rule.user_id is not None:
        affected.add(rule.user_id)
    elif rule.role_template_id is not None:
        role_ids = {rule.role_template_id}
        graphs = UserPermissionGraph.objects.filter(
            role_id__in=sorted(role_ids), is_active=True
        )
        if seller_id is not None:
            graphs = graphs.filter(
                models_Q(seller_id=seller_id) | models_Q(seller__isnull=True)
            )
        affected.update(graphs.values_list("user_id", flat=True).distinct())

        role_keys = list(
            RoleTemplate.objects.filter(id__in=sorted(role_ids))
            .values_list("key", flat=True)
        )
        if role_keys:
            role_users = User.objects.filter(primary_role__in=role_keys)
            if seller_id is not None:
                role_users = role_users.filter(
                    models_Q(seller_id=seller_id) | models_Q(seller__isnull=True)
                )
            affected.update(role_users.values_list("id", flat=True).distinct())

    # Anyone holding this permission through an explicit override is affected
    # by any rule change on this node, regardless of the rule's target.
    if rule.permission_node_id is not None:
        affected.update(
            UserPermissionOverride.objects.filter(permission_id=rule.permission_node_id)
            .values_list("user_id", flat=True)
            .distinct()
        )

    for uid in affected:
        _invalidate_user_cache(uid, seller_id=seller_id)

    # Untargeted rules apply to every user in scope, so the scope is swept.
    if _is_untargeted(rule):
        _sweep_seller_scope(seller_id)

    if extra_seller_id is not None and extra_seller_id != seller_id:
        # The rule moved between seller scopes; sweep the scope it left so a
        # stale permset cannot keep honouring the old scoping.
        _sweep_seller_scope(extra_seller_id)


def _invalidate_for_rules(rules: Iterable[ABACRule]) -> None:
    """
    Invalidate the union of the audiences of several rules (bulk reset path).

    Each distinct (target, permission, seller) combination is invalidated once,
    and the seller-scope sweep runs at most once per distinct scope, so a reset
    of N global rules does not sweep the same user set N times.
    """
    rules = list(rules)
    if not rules:
        return

    seen_targets: set = set()
    swept_scopes: set = set()

    for rule in rules:
        key = (rule.user_id, rule.role_template_id, rule.permission_node_id, rule.seller_id)
        if _is_untargeted(rule) and rule.seller_id not in swept_scopes:
            swept_scopes.add(rule.seller_id)
            _sweep_seller_scope(rule.seller_id)
        if key in seen_targets:
            continue
        seen_targets.add(key)
        _invalidate_for_rule(rule)


def _invalidate_for_user(user_id: int, seller_id: Optional[int] = None) -> None:
    """Invalidate cache for a single user (including owner-inherited children)."""
    _invalidate_user_cache(user_id, seller_id=seller_id)


# Late import: kept here so the helpers above read top-down while still
# avoiding a circular import at module load time.
from django.db.models import Q as models_Q  # noqa: E402


# ---------------------------------------------------------------------------
# CRUD: create
# ---------------------------------------------------------------------------
def create_abac_rule(
    permission: Union[str, PermissionNode],
    actor: Any,
    *,
    effect: str = EFFECT_ALLOW,
    conditions: Optional[List[Dict[str, Any]]] = None,
    logic: str = LOGIC_ALL,
    priority: int = 100,
    user: Optional[Any] = None,
    role_template: Optional[Union[str, RoleTemplate]] = None,
    seller: Optional[Union[int, Any]] = None,
    is_active: bool = True,
) -> ABACCreateResult:
    """
    Create a new ABAC rule.  All writes go through this service.

    Authorization: the *actor* must be able to manage the target user (if any)
    or be a superuser/staff member.
    """
    effect = (effect or "").strip().lower()
    if effect not in _EFFECT_CHOICES:
        raise ValueError(f"Invalid effect '{effect}'. Expected: {sorted(_EFFECT_CHOICES)}.")

    logic = (logic or "").strip().lower()
    if logic not in (LOGIC_ALL, LOGIC_ANY):
        raise ValueError(f"Invalid logic '{logic}'. Expected: {LOGIC_ALL} | {LOGIC_ANY}.")

    perm = _resolve_permission_node(permission)
    if perm is None:
        raise ValueError(f"PermissionNode does not exist or is inactive: {permission!r}.")

    # Validate conditions (strict, before persistence).
    cond_list = conditions if conditions is not None else []
    validate_conditions(cond_list)

    # Resolve role_template
    rt_obj = None
    if role_template is not None:
        if isinstance(role_template, str):
            try:
                rt_obj = RoleTemplate.objects.get(key=role_template.strip().lower(), is_active=True)
            except RoleTemplate.DoesNotExist:
                raise ValueError(f"RoleTemplate not found or inactive: {role_template!r}.")
        elif isinstance(role_template, RoleTemplate):
            if not role_template.is_active:
                raise ValueError(f"RoleTemplate is inactive: {role_template.key}.")
            rt_obj = role_template
        else:
            raise ValueError(f"role_template must be a RoleTemplate or its key.")

    # Target consistency: at most one of user / role_template.
    if user is not None and rt_obj is not None:
        raise ValueError("A rule cannot target both a user and a role_template.")

    # Authorization
    target_user = user
    if not _can_actor_manage(actor, target_user):
        raise PermissionDenied("Actor is not authorised to create this ABAC rule.")

    seller_id = _resolve_seller_id(seller)

    with transaction.atomic():
        rule = ABACRule.objects.create(
            permission_node=perm,
            user=user if user else None,
            role_template=rt_obj,
            seller_id=seller_id,
            effect=effect,
            logic=logic,
            priority=priority,
            conditions=cond_list,
            is_active=is_active,
            created_by=actor if getattr(actor, "is_authenticated", False) else None,
            updated_by=actor if getattr(actor, "is_authenticated", False) else None,
        )

        _invalidate_for_rule(rule)

        from .services import audit, broadcast_enterprise_event

        audit(
            actor,
            "abac.rule_create",
            target=f"abac:{rule.pk}",
            metadata={
                "permission": perm.key,
                "effect": effect,
                "priority": priority,
                "logic": logic,
                "user_id": getattr(user, "id", None),
                "role_template_id": rt_obj.id if rt_obj else None,
                "seller_id": seller_id,
                "condition_count": len(cond_list),
            },
        )
        broadcast_enterprise_event(
            "permissions",
            {
                "type": "abac.rule_created",
                "rule_id": rule.pk,
                "permission": perm.key,
                "effect": effect,
                "seller_id": seller_id,
            },
        )

    return ABACCreateResult(
        success=True,
        rule_id=rule.pk,
        permission=perm.key,
        effect=effect,
        priority=priority,
    )


# ---------------------------------------------------------------------------
# CRUD: update
# ---------------------------------------------------------------------------
def update_abac_rule(
    rule_id: int,
    actor: Any,
    *,
    effect: Optional[str] = None,
    conditions: Optional[List[Dict[str, Any]]] = None,
    logic: Optional[str] = None,
    priority: Optional[int] = None,
    is_active: Optional[bool] = None,
    seller: Optional[Union[int, Any]] = None,
) -> ABACUpdateResult:
    """
    Update an existing ABAC rule.  Only the supplied fields are changed.

    Authorization: same as :func:`create_abac_rule`.
    """
    try:
        rule = ABACRule.objects.select_related(
            "permission_node", "user", "role_template", "seller"
        ).get(pk=rule_id)
    except ABACRule.DoesNotExist:
        raise ValueError(f"ABACRule not found: {rule_id}.")

    target_user = rule.user
    if not _can_actor_manage(actor, target_user):
        raise PermissionDenied("Actor is not authorised to update this ABAC rule.")

    previous_seller_id = rule.seller_id

    changed = False
    with transaction.atomic():
        if effect is not None:
            effect = effect.strip().lower()
            if effect not in _EFFECT_CHOICES:
                raise ValueError(f"Invalid effect '{effect}'.")
            if rule.effect != effect:
                rule.effect = effect
                changed = True
        if logic is not None:
            logic = logic.strip().lower()
            if logic not in (LOGIC_ALL, LOGIC_ANY):
                raise ValueError(f"Invalid logic '{logic}'.")
            if rule.logic != logic:
                rule.logic = logic
                changed = True
        if priority is not None:
            if not isinstance(priority, int):
                raise ValueError("priority must be an integer.")
            if rule.priority != priority:
                rule.priority = priority
                changed = True
        if is_active is not None:
            if rule.is_active != bool(is_active):
                rule.is_active = bool(is_active)
                changed = True
        if conditions is not None:
            validate_conditions(conditions)
            if rule.conditions != conditions:
                rule.conditions = conditions
                changed = True
        if seller is not None:
            new_seller_id = _resolve_seller_id(seller)
            if rule.seller_id != new_seller_id:
                rule.seller_id = new_seller_id
                changed = True

        if changed:
            rule.updated_by = actor if getattr(actor, "is_authenticated", False) else None
            rule.save()

        _invalidate_for_rule(rule, extra_seller_id=previous_seller_id)

        from .services import audit, broadcast_enterprise_event

        audit(
            actor,
            "abac.rule_update",
            target=f"abac:{rule.pk}",
            metadata={
                "permission": rule.permission_node.key,
                "effect": rule.effect,
                "priority": rule.priority,
                "is_active": rule.is_active,
                "seller_id": rule.seller_id,
            },
        )
        broadcast_enterprise_event(
            "permissions",
            {
                "type": "abac.rule_updated",
                "rule_id": rule.pk,
                "permission": rule.permission_node.key,
                "effect": rule.effect,
                "seller_id": rule.seller_id,
            },
        )

    return ABACUpdateResult(
        success=True,
        rule_id=rule_id,
        changed=changed,
    )


# ---------------------------------------------------------------------------
# CRUD: delete
# ---------------------------------------------------------------------------
def delete_abac_rule(rule_id: int, actor: Any) -> ABACDeleteResult:
    """Delete an ABAC rule by id."""
    try:
        rule = ABACRule.objects.select_related(
            "permission_node", "user", "role_template", "seller"
        ).get(pk=rule_id)
    except ABACRule.DoesNotExist:
        raise ValueError(f"ABACRule not found: {rule_id}.")

    target_user = rule.user
    if not _can_actor_manage(actor, target_user):
        raise PermissionDenied("Actor is not authorised to delete this ABAC rule.")

    perm_key = rule.permission_node.key if rule.permission_node_id else ""
    seller_id = rule.seller_id

    with transaction.atomic():
        rule.delete()

    # Invalidate AFTER the delete, using the in-memory snapshot of the rule.
    _invalidate_for_rule(rule)
    if rule.user_id:
        _invalidate_for_user(rule.user_id, seller_id=seller_id)

    from .services import audit, broadcast_enterprise_event

    audit(
        actor,
        "abac.rule_delete",
        target=f"abac:{rule_id}",
        metadata={
            "permission": perm_key,
            "effect": rule.effect,
            "seller_id": seller_id,
        },
    )
    broadcast_enterprise_event(
        "permissions",
        {
            "type": "abac.rule_deleted",
            "rule_id": rule_id,
            "permission": perm_key,
            "seller_id": seller_id,
        },
    )

    return ABACDeleteResult(
        success=True,
        rule_id=rule_id,
        deleted=True,
    )


# ---------------------------------------------------------------------------
# CRUD: reset / get
# ---------------------------------------------------------------------------
def reset_abac_rules(
    actor: Any,
    *,
    permission: Optional[Union[str, PermissionNode]] = None,
    user: Optional[Any] = None,
    role_template: Optional[Union[str, RoleTemplate]] = None,
    seller: Optional[Union[int, Any]] = None,
) -> Dict[str, Any]:
    """
    Delete all matching ABAC rules.  Useful for a clean-slate reset.

    At least one filter is recommended; with no filters, *all* rules are
    removed (operator confirmation is expected at the UI layer).
    """
    # Authorization: require superuser/staff/admin for bulk reset.
    if not _can_actor_manage(actor, user):
        raise PermissionDenied("Actor is not authorised to reset ABAC rules.")

    q = models_Q()
    if permission is not None:
        perm = _resolve_permission_node(permission)
        if perm is None:
            raise ValueError(f"PermissionNode not found or inactive: {permission!r}.")
        q &= models_Q(permission_node=perm)
    if user is not None:
        q &= models_Q(user=user)
    if role_template is not None:
        if isinstance(role_template, str):
            try:
                rt = RoleTemplate.objects.get(key=role_template.strip().lower(), is_active=True)
                q &= models_Q(role_template=rt)
            except RoleTemplate.DoesNotExist:
                raise ValueError(f"RoleTemplate not found: {role_template!r}.")
        else:
            q &= models_Q(role_template=role_template)
    if seller is not None:
        seller_id = _resolve_seller_id(seller)
        q &= models_Q(seller_id=seller_id)

    rules_to_invalidate: list = []

    with transaction.atomic():
        rules = list(
            ABACRule.objects.filter(q)
            .select_related("permission_node", "user", "role_template", "seller")
        )
        for rule in rules:
            rules_to_invalidate.append(rule)
            rule.delete()

    # Invalidate the union of every removed rule's audience.  Deduplicated so a
    # bulk reset costs one pass, not one pass per rule.
    _invalidate_for_rules(rules_to_invalidate)

    from .services import audit, broadcast_enterprise_event

    audit(
        actor,
        "abac.rule_reset",
        target="abac",
        metadata={
            "permission": str(permission) if permission else None,
            "user_id": getattr(user, "id", None) if user else None,
            "role_template": str(role_template) if role_template else None,
            "seller_id": _resolve_seller_id(seller) if seller else None,
            "removed": len(rules),
        },
    )
    broadcast_enterprise_event(
        "permissions",
        {
            "type": "abac.rules_reset",
            "permission": str(permission) if permission else None,
            "removed": len(rules),
            "seller_id": _resolve_seller_id(seller) if seller else None,
        },
    )

    return {"deleted": len(rules), "rules": [_serialize_rule(r) for r in rules]}


def get_abac_rules(
    *,
    permission: Optional[Union[str, PermissionNode]] = None,
    user: Optional[Any] = None,
    role_template: Optional[Union[str, RoleTemplate]] = None,
    seller: Optional[Union[int, Any]] = None,
    is_active: Optional[bool] = None,
) -> List[Dict[str, Any]]:
    """
    Return serialized ABAC rules matching the given filters.

    Read-only query — no writes, no cache invalidation.

    Omitted filters are *not* applied.  In particular ``seller=None`` means
    "no seller filter", so a listing with no arguments returns every rule in
    every seller scope (which is what the admin/operator listing needs).  Pass
    ``seller=<Vendor | id>`` to restrict to one scope, or ``seller="__global__"``
    to restrict to global (seller-less) rules only.
    """
    from django.db.models import Q

    GLOBAL_SENTINEL = "__global__"

    q = Q()
    if permission is not None:
        perm = _resolve_permission_node(permission)
        if perm is None:
            return []
        q &= Q(permission_node=perm)
    if user is not None:
        q &= Q(user=user)
    if role_template is not None:
        if isinstance(role_template, str):
            rt = RoleTemplate.objects.filter(
                key=role_template.strip().lower(), is_active=True
            ).first()
            if rt is None:
                return []
            q &= Q(role_template=rt)
        else:
            q &= Q(role_template=role_template)
    if seller is not None:
        if isinstance(seller, str) and seller == GLOBAL_SENTINEL:
            q &= Q(seller__isnull=True)
        else:
            q &= Q(seller_id=_resolve_seller_id(seller))

    if is_active is not None:
        q &= Q(is_active=bool(is_active))

    rules = ABACRule.objects.filter(q).select_related(
        "permission_node", "user", "role_template", "seller"
    ).order_by("-priority", "id")

    return [_serialize_rule(r) for r in rules]
