"""
Step 2C-B: **visual** ABAC read model + catalogue for the admin UI.

Why this module exists
----------------------
The Step 2C-A backend stores ABAC conditions as JSON because that is the right
storage format.  A *normal administrator* must never see, edit, or reason about
that JSON.  This module is the translation layer that makes that possible:

    stored canonical JSON  <-->  visual descriptor  <-->  rendered UI controls

A "visual descriptor" is a small, JSON-safe dict describing *what the admin
chose* in the builder (object / attribute / operator / value) using friendly
vocabulary.  It deliberately contains no Python model names, no internal
operator tokens and no nested rule trees:

    {
      "type": "compare",
      "object": "order",          # friendly object key
      "attribute": "amount",      # whitelisted evaluator field
      "operator": "lte",          # friendly operator key ("≤")
      "value_kind": "currency",
      "value": "50000",
      "negate": False
    }

Two hard guarantees
-------------------
1. :func:`deserialize_condition` only accepts descriptors that resolve against
   the shipped :data:`FIELD_CATALOG` / :data:`OPERATOR_CATALOG`.  Anything else
   raises :class:`ConditionValidationError`.  A crafted request therefore cannot
   introduce an operator, a field or a structure the catalogue does not offer.
2. The canonical dict produced is then handed to
   :func:`enterprise_control.abac_service.validate_conditions` (via the write
   service), so the Step 2C-A strict schema remains the final authority.

Truthfulness contract
---------------------
Every attribute in :data:`FIELD_CATALOG` maps onto a field that the Step 2C-A
evaluator whitelist can actually read
(:data:`abac_service._DEFAULT_USER_FIELDS` /
:data:`abac_service._DEFAULT_RESOURCE_FIELDS` /
:data:`abac_service._DEFAULT_SELLER_FIELDS`, widened only by the project's
``settings.ABAC_*_FIELDS`` extension points).  A rule can therefore never be
saved that is guaranteed to fail at evaluation time because of a typo in a field
name.  Field resolution fails closed per value: an attribute the concrete record
does not carry resolves to ``None`` and the condition simply does not pass.

This module is read-only with respect to the database: it never creates,
updates or deletes an ``ABACRule``.  All writes remain in
:mod:`enterprise_control.abac_service`.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .abac_service import (
    ABACContext,
    ConditionValidationError,
    EFFECT_ALLOW,
    EFFECT_DENY,
    LOGIC_ALL,
    LOGIC_ANY,
    _fetch_rules,
    _get_extra_fields,
    _normalize_operator,
    _resolve_permission_nodes,
    evaluate_condition,
    get_effective_abac_decision,
)
from .models import ABACRule

# ---------------------------------------------------------------------------
# Vocabulary constants
# ---------------------------------------------------------------------------
EFFECT_LABELS = {EFFECT_ALLOW: "Allow", EFFECT_DENY: "Deny"}
EFFECT_ICONS = {EFFECT_ALLOW: "bi-check-circle-fill", EFFECT_DENY: "bi-slash-circle-fill"}
EFFECT_SHORT = {EFFECT_ALLOW: "ALLOW", EFFECT_DENY: "DENY"}

LOGIC_LABELS = {LOGIC_ALL: "Match all conditions", LOGIC_ANY: "Match any condition"}
LOGIC_SHORT = {LOGIC_ALL: "ALL", LOGIC_ANY: "ANY"}

# Sentinels a *visual* value may carry.  They are resolved server-side to real
# values before they ever reach the evaluator, so a client can never inject an
# arbitrary id by claiming "this is the current user".
CURRENT_USER = "__current_user__"
NO_OWNER = "__no_owner__"
MY_BRANCH = "__my_branch__"
MY_DEPARTMENT = "__my_department__"
MY_COMPANY = "__my_company__"

# Value control kinds -> which control the UI renders.
KIND_NUMBER = "number"
KIND_CURRENCY = "currency"
KIND_TEXT = "text"
KIND_CHOICE = "choice"
KIND_DATE = "date"
KIND_USER = "user"
KIND_BRANCH = "branch"
KIND_RECORD = "record"

# ---------------------------------------------------------------------------
# Operator catalogue — human labels only, never the internal tokens
# ---------------------------------------------------------------------------
OPERATOR_CATALOG: Tuple[Dict[str, Any], ...] = (
    {"value": "equals", "label": "Equals", "symbol": "=", "group": "compare"},
    {"value": "not_equals", "label": "Does not equal", "symbol": "≠", "group": "compare"},
    {"value": "contains", "label": "Contains", "symbol": "∋", "group": "compare"},
    {"value": "in", "label": "Is one of", "symbol": "∈", "group": "list"},
    {"value": "not_in", "label": "Is not one of", "symbol": "∉", "group": "list"},
    {"value": "lt", "label": "Less than", "symbol": "<", "group": "compare"},
    {"value": "lte", "label": "Less than or equal", "symbol": "≤", "group": "compare"},
    {"value": "gt", "label": "Greater than", "symbol": ">", "group": "compare"},
    {"value": "gte", "label": "Greater than or equal", "symbol": "≥", "group": "compare"},
)

OPERATOR_LABELS = {o["value"]: o["label"] for o in OPERATOR_CATALOG}
OPERATOR_SYMBOLS = {o["value"]: o["symbol"] for o in OPERATOR_CATALOG}
OPERATOR_GROUP = {o["value"]: o["group"] for o in OPERATOR_CATALOG}

# friendly operator key -> canonical evaluator operator
_CANONICAL_OPERATOR = {
    "equals": "field_equals",
    "not_equals": "field_not_equals",
    "contains": "field_contains",
    "in": "field_in",
    "not_in": "field_not_in",
    "lt": "field_lt",
    "lte": "field_lte",
    "gt": "field_gt",
    "gte": "field_gte",
}
# canonical evaluator operator -> friendly operator key
_FRIENDLY_OPERATOR = {v: k for k, v in _CANONICAL_OPERATOR.items()}

# One-click presets.  These are the three the spec calls out explicitly and they
# map onto no-argument operators, so they can never produce a bad condition.
PRESET_CATALOG: Tuple[Dict[str, Any], ...] = (
    {
        "value": "owner",
        "label": "Owner",
        "condition_label": "Only records created / owned by me",
        "summary": "Owner = me",
        "canonical": "object_owner",
        "help": "Restricts this permission to records whose owner is the selected user.",
    },
    {
        "value": "my_branch",
        "label": "Branch",
        "condition_label": "My branch only",
        "summary": "Branch = my branch",
        "canonical": "branch_match",
        "help": "Restricts this permission to records inside the user's own branch.",
    },
    {
        "value": "my_department",
        "label": "Department",
        "condition_label": "My department only",
        "summary": "Department = my department",
        "canonical": "department_match",
        "help": "Restricts this permission to records inside the user's own department.",
    },
)

_PRESET_BY_CANONICAL = {p["canonical"]: p for p in PRESET_CATALOG}

# Relationship picker — "Record X <op> <mine>".
RELATION_TARGETS: Tuple[Dict[str, Any], ...] = (
    {"value": "branch_id", "label": "My branch"},
    {"value": "department_id", "label": "My department"},
    {"value": "id", "label": "My user id"},
    {"value": "seller_id", "label": "My company"},
)

# ---------------------------------------------------------------------------
# Attribute helpers
# ---------------------------------------------------------------------------
_STATUS_CHOICES: Tuple[Dict[str, str], ...] = (
    ("draft", "Draft"),
    ("pending", "Pending"),
    ("approved", "Approved"),
    ("confirmed", "Confirmed"),
    ("in_progress", "In progress"),
    ("completed", "Completed"),
    ("delivered", "Delivered"),
    ("cancelled", "Cancelled"),
    ("returned", "Returned"),
    ("paid", "Paid"),
    ("unpaid", "Unpaid"),
    ("overdue", "Overdue"),
    ("open", "Open"),
    ("closed", "Closed"),
    ("active", "Active"),
    ("inactive", "Inactive"),
)
STATUS_CHOICES = tuple({"value": v, "label": l} for v, l in _STATUS_CHOICES)
_PAYMENT_CHOICES: Tuple[Dict[str, str], ...] = (
    ("unpaid", "Unpaid"),
    ("partial", "Partially paid"),
    ("paid", "Paid"),
    ("overdue", "Overdue"),
    ("refunded", "Refunded"),
)
PAYMENT_CHOICES = tuple({"value": v, "label": l} for v, l in _PAYMENT_CHOICES)

# Operator sets offered per value kind (keeps the UI from offering "Contains"
# on a currency field, which the evaluator would reject at runtime).
_KIND_OPERATORS: Dict[str, Tuple[str, ...]] = {
    KIND_CURRENCY: ("equals", "not_equals", "lt", "lte", "gt", "gte"),
    KIND_NUMBER: ("equals", "not_equals", "lt", "lte", "gt", "gte"),
    KIND_TEXT: ("equals", "not_equals", "contains"),
    KIND_CHOICE: ("equals", "not_equals", "in", "not_in"),
    KIND_DATE: ("equals", "not_equals", "lt", "lte", "gt", "gte"),
    KIND_USER: ("equals", "not_equals", "in", "not_in"),
    KIND_BRANCH: ("equals", "not_equals", "in", "not_in"),
    KIND_RECORD: ("equals", "not_equals", "in", "not_in"),
}


def _attr(field: str, label: str, kind: str, **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"value": field, "label": label, "kind": kind}
    out.update(extra)
    return out


# Every object that maps onto the Step 2C-A *resource* axis (i.e. "the record
# this permission acts on").  They deliberately share one attribute set so the
# UI never promises an attribute the evaluator cannot read.
_RECORD_ATTRIBUTES: Tuple[Dict[str, Any], ...] = (
    _attr("id", "Record ID", KIND_NUMBER),
    _attr("amount", "Amount", KIND_CURRENCY, currency="₹"),
    _attr("total", "Total", KIND_CURRENCY, currency="₹"),
    _attr("status", "Status", KIND_CHOICE, choices=STATUS_CHOICES),
    _attr("payment_status", "Payment Status", KIND_CHOICE, choices=PAYMENT_CHOICES),
    _attr("customer_id", "Customer", KIND_RECORD),
    _attr("salesperson_id", "Salesperson", KIND_USER),
    _attr("branch_id", "Branch", KIND_BRANCH),
    _attr("department_id", "Department", KIND_BRANCH),
    _attr("warehouse_id", "Warehouse", KIND_RECORD),
    _attr("seller_id", "Company", KIND_RECORD),
    _attr("owner_id", "Owner", KIND_USER),
    _attr("created_by_id", "Created by", KIND_USER),
    _attr("updated_by_id", "Updated by", KIND_USER),
    _attr("created_date", "Created date", KIND_DATE),
    _attr("due_date", "Due date", KIND_DATE),
)

_USER_ATTRIBUTES: Tuple[Dict[str, Any], ...] = (
    _attr("id", "User ID", KIND_NUMBER),
    _attr("email", "Email", KIND_TEXT),
    _attr("username", "Username", KIND_TEXT),
    _attr("mobile", "Mobile", KIND_TEXT),
    _attr("primary_role", "Role", KIND_TEXT),
    _attr("billing_role_type", "Billing role", KIND_TEXT),
    _attr("billing_child_role", "Child role", KIND_TEXT),
    _attr("branch_id", "Branch", KIND_BRANCH),
    _attr("department_id", "Department", KIND_BRANCH),
)

_SELLER_ATTRIBUTES: Tuple[Dict[str, Any], ...] = (
    _attr("id", "Company ID", KIND_NUMBER),
    _attr("name", "Company name", KIND_TEXT),
    _attr("subdomain", "Subdomain", KIND_TEXT),
)

_RECORD_OBJECTS: Tuple[Tuple[str, str], ...] = (
    ("order", "Order"),
    ("invoice", "Invoice"),
    ("customer", "Customer"),
    ("payment", "Payment"),
    ("product", "Product"),
    ("purchase", "Purchase"),
    ("expense", "Expense"),
    ("stock", "Stock Item"),
    ("report", "Report"),
    ("task", "Task"),
    ("lead", "Lead"),
    ("supplier", "Supplier"),
)

FIELD_CATALOG: Dict[str, Dict[str, Any]] = {}
for _key, _label in _RECORD_OBJECTS:
    FIELD_CATALOG[_key] = {
        "label": _label,
        "axis": "resource",
        "note": "Applies to the record this permission acts on.",
        "attributes": list(_RECORD_ATTRIBUTES),
    }
FIELD_CATALOG["user"] = {
    "label": "User",
    "axis": "user",
    "note": "Applies to the person performing the action.",
    "attributes": list(_USER_ATTRIBUTES),
}
FIELD_CATALOG["company"] = {
    "label": "Company",
    "axis": "seller",
    "note": "Applies to the company (tenant) record.",
    "attributes": list(_SELLER_ATTRIBUTES),
}
FIELD_CATALOG["branch"] = {
    "label": "Branch",
    "axis": "resource",
    "note": "Applies to the branch a record belongs to.",
    "attributes": [
        _attr("branch_id", "Branch", KIND_BRANCH),
        _attr("department_id", "Department", KIND_BRANCH),
        _attr("id", "Branch ID", KIND_NUMBER),
    ],
}

OBJECT_LABELS = {k: v["label"] for k, v in FIELD_CATALOG.items()}


def _attribute_index() -> Dict[str, Dict[str, Dict[str, Any]]]:
    return {obj: {a["value"]: a for a in spec["attributes"]} for obj, spec in FIELD_CATALOG.items()}


_ATTRIBUTE_INDEX = _attribute_index()


def _public_preset(preset: Dict[str, Any]) -> Dict[str, Any]:
    """
    Preset without its canonical operator token.

    The browser only ever sends ``preset`` back; the canonical operator is
    resolved server-side, so shipping it would leak an internal token for no gain.
    """
    return {k: v for k, v in preset.items() if k != "canonical"}


def build_catalog_payload() -> Dict[str, Any]:
    """
    JSON-ready catalogue consumed by the visual builder.

    Contains **only** friendly vocabulary: object labels, attribute labels,
    value-kind hints and operator labels.  No Python model names, no canonical
    operator tokens.
    """
    objects = []
    for key, spec in FIELD_CATALOG.items():
        attributes = []
        for a in spec["attributes"]:
            operators = [
                {
                    "value": op,
                    "label": OPERATOR_LABELS[op],
                    "symbol": OPERATOR_SYMBOLS[op],
                    "group": OPERATOR_GROUP[op],
                }
                for op in _KIND_OPERATORS.get(a["kind"], ("equals", "not_equals"))
            ]
            entry = {
                "value": a["value"],
                "label": a["label"],
                "kind": a["kind"],
                "operators": operators,
            }
            if a.get("currency"):
                entry["currency"] = a["currency"]
            if a.get("choices"):
                entry["choices"] = [dict(c) for c in a["choices"]]
            attributes.append(entry)
        objects.append(
            {
                "value": key,
                "label": spec["label"],
                "note": spec["note"],
                "attributes": attributes,
            }
        )
    return {
        "objects": objects,
        "operators": [dict(o) for o in OPERATOR_CATALOG],
        "presets": [_public_preset(p) for p in PRESET_CATALOG],
        "relation_targets": [dict(r) for r in RELATION_TARGETS],
        "logics": [
            {"value": LOGIC_ALL, "label": LOGIC_LABELS[LOGIC_ALL], "short": LOGIC_SHORT[LOGIC_ALL]},
            {"value": LOGIC_ANY, "label": LOGIC_LABELS[LOGIC_ANY], "short": LOGIC_SHORT[LOGIC_ANY]},
        ],
        "effects": [
            {
                "value": EFFECT_ALLOW,
                "label": EFFECT_LABELS[EFFECT_ALLOW],
                "icon": EFFECT_ICONS[EFFECT_ALLOW],
                "help": "Access is granted only while every listed condition passes.",
            },
            {
                "value": EFFECT_DENY,
                "label": EFFECT_LABELS[EFFECT_DENY],
                "icon": EFFECT_ICONS[EFFECT_DENY],
                "help": "Access is blocked whenever the listed conditions pass. A deny always wins.",
            },
        ],
    }


# ---------------------------------------------------------------------------
# Value formatting
# ---------------------------------------------------------------------------
def _fmt_currency(value: Any, symbol: str = "₹") -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return f"{symbol}{value}"
    if num.is_integer():
        return f"{symbol}{int(num):,}"
    return f"{symbol}{num:,.2f}"


def _fmt_value(value: Any, kind: str, symbol: str = "₹") -> str:
    if value is None:
        return "—"
    if kind == KIND_CURRENCY:
        return _fmt_currency(value, symbol)
    if kind == KIND_NUMBER:
        try:
            num = float(value)
        except (TypeError, ValueError):
            return str(value)
        return str(int(num)) if num.is_integer() else f"{num:,}"
    if kind == KIND_DATE:
        text = str(value)
        return text[:10] if len(text) >= 10 else text
    return str(value)


def _choice_label(object_key: str, attribute: str, raw: Any) -> str:
    attr = _ATTRIBUTE_INDEX.get(object_key, {}).get(attribute)
    for choice in (attr or {}).get("choices", ()) or ():
        if str(choice.get("value")) == str(raw):
            return choice.get("label") or str(raw)
    return str(raw)


# ---------------------------------------------------------------------------
# Human summary of a stored condition (never a dict dump)
# ---------------------------------------------------------------------------
def _attribute_label_for_field(field: str) -> str:
    """Friendly label for a bare evaluator field name (or "" when unknown)."""
    return (field_info(field) or {}).get("label", "") or ""


def describe_condition(cond: Dict[str, Any], *, negation: Optional[bool] = None) -> str:
    """
    One human sentence for one stored condition.

    ``negation`` defaults to the condition's own ``not`` flag, so a stored
    negated condition can never be described without its ``NOT (...)`` wrapper.
    """
    cond = cond if isinstance(cond, dict) else {}
    if negation is None:
        negation = bool(cond.get("not") is True)
    op = _normalize_operator(cond.get("operator", ""))

    preset = _PRESET_BY_CANONICAL.get(op)
    if preset is not None:
        text = preset["condition_label"]
        return f"NOT ({text})" if negation else text

    if op == "user_field_equals_object_field":
        obj_field = cond.get("object_field") or ""
        user_field = cond.get("user_field") or ""
        obj_label = _attribute_label_for_field(obj_field) or obj_field
        target = next(
            (r["label"] for r in RELATION_TARGETS if r["value"] == user_field),
            _attribute_label_for_field(user_field) or user_field,
        )
        text = f"{obj_label} equals {target}"
        return f"NOT ({text})" if negation else text

    if op == "time_between":
        text = f"Between {cond.get('start', '?')} and {cond.get('end', '?')}"
        return f"NOT ({text})" if negation else text

    field = cond.get("field") or ""
    value = cond.get("value")
    info = field_info(field)
    label = info["label"]
    kind = info["kind"]

    friendly = _FRIENDLY_OPERATOR.get(op)
    if friendly is None:
        # An operator this module does not know (a hand-written/legacy rule, or
        # a future extension).  Never echo the internal token back to the admin.
        text = "Custom condition (not editable in the visual builder)"
        return f"NOT ({text})" if negation else text

    if op in ("field_in", "field_not_in"):
        items = value if isinstance(value, list) else [value]
        rendered = [_choice_label(info["object"], field, v) for v in items]
        joined = ", ".join(rendered)
        text = f"{label} is one of: {joined}"
        if op == "field_not_in":
            text = f"{label} is not one of: {joined}"
        return f"NOT ({text})" if negation else text

    symbol = OPERATOR_SYMBOLS.get(friendly, "=")
    verb = OPERATOR_LABELS.get(friendly, friendly).lower()
    if kind == KIND_CURRENCY:
        text = f"{label} {symbol} {_fmt_value(value, kind, info.get('currency') or '₹')}"
    elif kind == KIND_CHOICE:
        text = f"{label} {verb} {_choice_label(info['object'], field, value)}"
    else:
        text = f"{label} {verb} {_fmt_value(value, kind)}"
    return f"NOT ({text})" if negation else text


def describe_conditions(conditions: Sequence[Dict[str, Any]], logic: str = LOGIC_ALL) -> str:
    """A single line summarising a whole rule."""
    parts = [describe_condition(c) for c in (conditions or [])]
    if not parts:
        return "No conditions — this rule never changes access"
    joiner = " AND " if (logic or LOGIC_ALL) == LOGIC_ALL else " OR "
    return joiner.join(parts)


# ---------------------------------------------------------------------------
# field -> label/kind reverse lookup (used when reading a stored rule)
# ---------------------------------------------------------------------------
def field_info(field: str) -> Dict[str, Any]:
    """
    Resolve a stored evaluator field name back to friendly metadata.

    Searched across every catalogue object; the first match wins.  Falls back to
    a neutral description so an extension field configured in ``settings`` still
    renders readably.
    """
    for obj_key, attrs in _ATTRIBUTE_INDEX.items():
        attr = attrs.get(field)
        if attr is not None:
            out = dict(attr)
            out["object"] = obj_key
            out["object_label"] = OBJECT_LABELS.get(obj_key, obj_key)
            return out
    pretty = " ".join(w.capitalize() for w in str(field or "").split("_")) or "Value"
    return {
        "value": field,
        "label": pretty,
        "kind": KIND_TEXT,
        "object": "",
        "object_label": "",
    }


# ---------------------------------------------------------------------------
# canonical -> visual  (reading)
# ---------------------------------------------------------------------------
def serialize_condition(cond: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert one stored canonical condition into a visual descriptor.

    Never raises: an unrecognised stored condition degrades into an ``opaque``
    descriptor carrying only its human summary, so the UI still renders
    something readable instead of raw JSON.
    """
    cond = cond if isinstance(cond, dict) else {}
    op = _normalize_operator(cond.get("operator", ""))
    negate = bool(cond.get("not") is True)

    preset = _PRESET_BY_CANONICAL.get(op)
    if preset is not None:
        return {
            "type": "preset",
            "preset": preset["value"],
            "label": preset["condition_label"],
            "summary": preset["summary"],
            "negate": negate,
        }

    if op == "user_field_equals_object_field":
        obj_field = cond.get("object_field") or ""
        user_field = cond.get("user_field") or ""
        obj_meta = field_info(obj_field)
        target = next((r for r in RELATION_TARGETS if r["value"] == user_field), None)
        attr_meta = field_info(obj_field)
        for obj_key, attrs in _ATTRIBUTE_INDEX.items():
            if obj_field in attrs:
                return {
                    "type": "relation",
                    "object": obj_key,
                    "object_label": OBJECT_LABELS.get(obj_key, obj_key),
                    "attribute": obj_field,
                    "attribute_label": attr_meta["label"],
                    "value_kind": attr_meta["kind"],
                    "operator": "equals",
                    "relation_target": user_field,
                    "relation_label": (target or {}).get("label", field_info(user_field)["label"]),
                    "negate": negate,
                }
        return {
            "type": "opaque",
            "summary": describe_condition(cond),
            "negate": negate,
        }

    if op == "time_between":
        return {
            "type": "time",
            "start": str(cond.get("start") or ""),
            "end": str(cond.get("end") or ""),
            "negate": negate,
        }

    field = cond.get("field") or ""
    info = field_info(field)
    friendly = _FRIENDLY_OPERATOR.get(op)
    if friendly is None:
        return {"type": "opaque", "summary": describe_condition(cond), "negate": negate}

    value = cond.get("value")
    descriptor: Dict[str, Any] = {
        "type": "list" if friendly in ("in", "not_in") else "compare",
        "attribute": field,
        "attribute_label": info["label"],
        "value_kind": info["kind"],
        "operator": friendly,
        "operator_label": OPERATOR_LABELS[friendly],
        "operator_symbol": OPERATOR_SYMBOLS[friendly],
        "negate": negate,
    }
    if info.get("object"):
        descriptor["object"] = info["object"]
        descriptor["object_label"] = info["object_label"]
    if info.get("currency"):
        descriptor["currency"] = info["currency"]
    if info.get("choices"):
        descriptor["choices"] = [dict(c) for c in info["choices"]]
    if friendly in ("in", "not_in"):
        items = value if isinstance(value, list) else [value]
        descriptor["values"] = [
            {"value": _raw_value_for_choice(items, c, info), "label": _choice_label(info["object"], field, c)}
            for c in items
        ]
    else:
        descriptor["value"] = _coerce_out(value, info["kind"])
        if info["kind"] == KIND_CHOICE:
            descriptor["value_label"] = _choice_label(info["object"], field, value)
        if info["kind"] == KIND_USER and str(value) == "":
            descriptor["value_label"] = "Anyone"
    return descriptor


def _raw_value_for_choice(items: Sequence[Any], choice: Any, info: Dict[str, Any]) -> Any:
    """Echo back the original scalar so the chip keeps its real type."""
    for it in items:
        if str(it) == str(choice):
            return _coerce_out(it, info["kind"])
    return _coerce_out(choice, info["kind"])


def _coerce_out(value: Any, kind: str) -> Any:
    """Stored value -> the string the smart control should display."""
    if value is None:
        return ""
    if kind in (KIND_CURRENCY, KIND_NUMBER):
        try:
            num = float(value)
        except (TypeError, ValueError):
            return str(value)
        return str(int(num)) if num.is_integer() else str(num)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


# ---------------------------------------------------------------------------
# visual -> canonical  (writing)  — the only bridge the UI is allowed to use
# ---------------------------------------------------------------------------
def deserialize_condition(
    visual: Any,
    *,
    current_user: Any = None,
    user_branch_id: Any = None,
    user_department_id: Any = None,
    user_seller_id: Any = None,
) -> Dict[str, Any]:
    """
    Convert one visual descriptor into a validated canonical condition.

    Raises :class:`ConditionValidationError` for anything outside the shipped
    catalogue.  Sentinel values ("current user", "my branch", …) are resolved
    here — server-side — so the browser can never choose an arbitrary id.
    """
    if not isinstance(visual, dict):
        raise ConditionValidationError("each condition must be an object")

    vtype = (visual.get("type") or "").strip().lower()
    negate = bool(visual.get("negate") is True)

    def _finish(cond: Dict[str, Any]) -> Dict[str, Any]:
        if negate:
            cond["not"] = True
        return cond

    if vtype == "preset":
        preset_value = (visual.get("preset") or "").strip().lower()
        preset = next((p for p in PRESET_CATALOG if p["value"] == preset_value), None)
        if preset is None:
            raise ConditionValidationError(f"unknown preset '{visual.get('preset')}'")
        return _finish({"operator": preset["canonical"]})

    if vtype == "time":
        start = (visual.get("start") or "").strip()
        end = (visual.get("end") or "").strip()
        if not start or not end:
            raise ConditionValidationError("a time window needs both a start and an end")
        return _finish({"operator": "time_between", "start": start, "end": end})

    if vtype == "relation":
        obj_key = (visual.get("object") or "").strip()
        attribute = (visual.get("attribute") or "").strip()
        target = (visual.get("relation_target") or "").strip()
        _require_attribute(obj_key, attribute)
        if target not in {r["value"] for r in RELATION_TARGETS}:
            raise ConditionValidationError(f"unknown relationship target '{target}'")
        cond: Dict[str, Any] = {
            "operator": "user_field_equals_object_field",
            "user_field": target,
            "object_field": attribute,
        }
        # "does not equal my branch" is the same comparison, negated.
        if (visual.get("operator") or "equals").strip().lower() == "not_equals":
            negate = not negate
        return _finish(cond)

    if vtype in ("compare", "list"):
        obj_key = (visual.get("object") or "").strip()
        attribute = (visual.get("attribute") or "").strip()
        attr = _require_attribute(obj_key, attribute)
        operator = (visual.get("operator") or "").strip().lower()
        if operator not in _CANONICAL_OPERATOR:
            raise ConditionValidationError(f"unknown operator '{operator}'")
        canonical = _CANONICAL_OPERATOR[operator]
        allowed = _KIND_OPERATORS.get(attr["kind"], ())
        if operator not in allowed:
            raise ConditionValidationError(
                f"operator '{OPERATOR_LABELS.get(operator, operator)}' cannot be used with '{attr['label']}'"
            )

        if operator in ("in", "not_in"):
            raw_values = visual.get("values")
            if not isinstance(raw_values, list) or not raw_values:
                raise ConditionValidationError("select at least one value")
            values: List[Any] = []
            for entry in raw_values:
                if isinstance(entry, dict):
                    entry = entry.get("value")
                values.append(
                    _resolve_value(entry, attr, kind_only=True,
                                   current_user=current_user, user_branch_id=user_branch_id,
                                   user_department_id=user_department_id,
                                   user_seller_id=user_seller_id)
                )
            return _finish({"operator": canonical, "field": attribute, "value": values})

        raw = visual.get("value")
        value = _resolve_value(
            raw, attr,
            current_user=current_user, user_branch_id=user_branch_id,
            user_department_id=user_department_id, user_seller_id=user_seller_id,
        )
        return _finish({"operator": canonical, "field": attribute, "value": value})

    raise ConditionValidationError(f"unknown condition type '{visual.get('type')}'")


def _require_attribute(object_key: str, attribute: str) -> Dict[str, Any]:
    obj_key = (object_key or "").strip()
    attrs = _ATTRIBUTE_INDEX.get(obj_key)
    if attrs is None:
        raise ConditionValidationError(f"unknown object '{object_key}'")
    attr = attrs.get(attribute)
    if attr is None:
        raise ConditionValidationError(f"unknown attribute '{attribute}' for {obj_key}")
    return attr


def _resolve_value(
    raw: Any,
    attr: Dict[str, Any],
    *,
    kind_only: bool = False,
    current_user: Any = None,
    user_branch_id: Any = None,
    user_department_id: Any = None,
    user_seller_id: Any = None,
) -> Any:
    """Turn a UI value (possibly a sentinel) into a storable scalar."""
    text = "" if raw is None else str(raw).strip()

    if text == CURRENT_USER:
        user_id = getattr(current_user, "id", None)
        if user_id is None:
            raise ConditionValidationError("'current user' is not available in this context")
        return int(user_id)

    if text == MY_BRANCH:
        if user_branch_id is None:
            raise ConditionValidationError("this user has no branch assigned")
        return int(user_branch_id)
    if text == MY_DEPARTMENT:
        if user_department_id is None:
            raise ConditionValidationError("this user has no department assigned")
        return int(user_department_id)
    if text == MY_COMPANY:
        if user_seller_id is None:
            raise ConditionValidationError("this user has no company assigned")
        return int(user_seller_id)
    if text == NO_OWNER:
        # "Owned by nobody" is expressed as a comparison against a value that
        # cannot exist, so it stays a readable rule instead of a magic token.
        return -1

    if not text:
        raise ConditionValidationError(f"a value is required for '{attr['label']}'")

    kind = attr["kind"]
    if kind in (KIND_CURRENCY, KIND_NUMBER):
        try:
            num = float(text.replace(",", "").replace("₹", "").strip())
        except (TypeError, ValueError):
            raise ConditionValidationError(f"'{attr['label']}' needs a number")
        return int(num) if num.is_integer() else num
    if kind == KIND_DATE:
        return text
    return text


def deserialize_conditions(
    visuals: Any,
    *,
    current_user: Any = None,
    user_branch_id: Any = None,
    user_department_id: Any = None,
    user_seller_id: Any = None,
) -> List[Dict[str, Any]]:
    """Bulk form; returns a canonical ``conditions`` list ready for the service."""
    if visuals is None:
        return []
    if not isinstance(visuals, list):
        raise ConditionValidationError("conditions must be a list")
    if len(visuals) > 25:
        raise ConditionValidationError("a rule can hold at most 25 conditions")
    return [
        deserialize_condition(
            v,
            current_user=current_user,
            user_branch_id=user_branch_id,
            user_department_id=user_department_id,
            user_seller_id=user_seller_id,
        )
        for v in visuals
    ]


# ---------------------------------------------------------------------------
# Rule serialization
# ---------------------------------------------------------------------------
def _target_label(rule: ABACRule) -> Dict[str, Any]:
    if rule.user_id:
        name = getattr(rule.user, "email", "") or f"User #{rule.user_id}"
        return {"scope": "user", "label": f"This user — {name}", "short": "This user"}
    if rule.role_template_id:
        rt = rule.role_template
        label = getattr(rt, "label", "") or getattr(rt, "key", "") or f"Role #{rule.role_template_id}"
        return {"scope": "role", "label": f"Role — {label}", "short": str(label)}
    return {"scope": "company", "label": "Everyone in this company", "short": "Everyone"}


def serialize_rule(rule: ABACRule, *, seller_label: str = "") -> Dict[str, Any]:
    """Stored rule -> fully visual, human-readable descriptor."""
    conditions = rule.conditions if isinstance(rule.conditions, list) else []
    visuals = [serialize_condition(c) for c in conditions]
    perm_key = rule.permission_node.key if rule.permission_node_id else ""
    return {
        "id": rule.id,
        "permission_key": perm_key,
        "permission_label": (getattr(rule.permission_node, "label", "") or perm_key),
        "effect": rule.effect,
        "effect_label": EFFECT_LABELS.get(rule.effect, rule.effect),
        "effect_icon": EFFECT_ICONS.get(rule.effect, "bi-circle-fill"),
        "effect_short": EFFECT_SHORT.get(rule.effect, (rule.effect or "").upper()),
        "logic": rule.logic,
        "logic_label": LOGIC_LABELS.get(rule.logic, rule.logic),
        "logic_short": LOGIC_SHORT.get(rule.logic, (rule.logic or "").upper()),
        "priority": rule.priority,
        "is_active": bool(rule.is_active),
        "target": _target_label(rule),
        "seller_id": rule.seller_id,
        "seller_scope": seller_label or ("All companies" if rule.seller_id is None else f"Company #{rule.seller_id}"),
        "conditions": visuals,
        "condition_count": len(visuals),
        "summary": [describe_condition(c) for c in conditions],
        "summary_line": describe_conditions(conditions, rule.logic),
    }


def summarize_rule_html(rule: ABACRule) -> str:
    """Escaped, human summary line for a rule (single string, never markup)."""
    return describe_conditions(rule.conditions if isinstance(rule.conditions, list) else [], rule.logic)


# ---------------------------------------------------------------------------
# Batched rule loading (constant number of queries)
# ---------------------------------------------------------------------------
def build_rules_map(
    user: Any,
    permission_keys: Iterable[str],
    *,
    seller_id: Optional[int] = None,
    targeting: Any = None,
    active_only: bool = False,
) -> Dict[str, List[ABACRule]]:
    """
    Every rule that *applies to this user* for each key, in ONE query.

    Scope mirrors the evaluator exactly (``_seller_scope_q`` + ``_targeting_q``):
    global rules, this user's own rules, and rules targeted at one of the user's
    effective roles.  Another seller's rules and another user's private rules are
    never returned, so the payload cannot leak them.

    ``active_only=False`` (the default) is what the UI needs: it also returns
    *disabled* rules so the rule list can offer "Enable".
    """
    from .abac_service import ABACTargetingContext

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
        active_only=active_only,
    )
    out: Dict[str, List[ABACRule]] = {}
    for rule in rules:
        out.setdefault(rule.permission_node.key, []).append(rule)
    return out


def summarize_row_rules(rules: Sequence[ABACRule]) -> Dict[str, Any]:
    """
    Compact per-row ABAC state for the matrix — text + counts, never JSON.

    Returns a dict shaped for a badge:
        ``{"state": ..., "label": ..., "tone": ..., "count": n,
           "allow": n, "deny": n, "disabled": n, "search": "..."}``
    """
    total = len(rules)
    active = [r for r in rules if r.is_active]
    disabled = total - len(active)
    allow_active = sum(1 for r in active if r.effect == EFFECT_ALLOW)
    deny_active = sum(1 for r in active if r.effect == EFFECT_DENY)

    if deny_active:
        state, label, tone = "deny", "ABAC Deny", "danger"
    elif allow_active:
        state, label, tone = "restricted", "ABAC Restricted", "warning"
    elif total:
        state, label, tone = "disabled", "Conditions Off", "secondary"
    else:
        state, label, tone = "none", "No Conditions", "light"

    words = [label]
    if state == "restricted":
        words.append(f"{len(active)} condition rule" if len(active) == 1 else f"{len(active)} condition rules")
    elif state == "deny":
        words.append(f"{deny_active} deny rule" if deny_active == 1 else f"{deny_active} deny rules")
    elif state == "disabled":
        words.append(f"{disabled} disabled")

    search_terms = list(words)
    for rule in active[:3]:
        for cond in (rule.conditions if isinstance(rule.conditions, list) else []):
            search_terms.append(describe_condition(cond))

    return {
        "state": state,
        "label": label,
        "tone": tone,
        "count": total,
        "active": len(active),
        "allow": allow_active,
        "deny": deny_active,
        "disabled": disabled,
        "detail": " · ".join(words[1:]) if len(words) > 1 else "",
        "search": " ".join(str(t) for t in search_terms).lower(),
    }


# ---------------------------------------------------------------------------
# Test-access context
# ---------------------------------------------------------------------------
TEST_CONTEXT_FIELDS: Tuple[Dict[str, Any], ...] = (
    {
        "key": "user_branch_id",
        "label": "My branch",
        "group": "User",
        "kind": KIND_BRANCH,
        "help": "The branch of the person being tested.",
    },
    {
        "key": "branch_id",
        "label": "Record branch",
        "group": "Record",
        "kind": KIND_BRANCH,
        "help": "The branch the record belongs to.",
    },
    {
        "key": "department_id",
        "label": "Record department",
        "group": "Record",
        "kind": KIND_BRANCH,
    },
    {
        "key": "amount",
        "label": "Record amount",
        "group": "Record",
        "kind": KIND_CURRENCY,
        "currency": "₹",
        "help": "Used by amount limit rules.",
    },
    {
        "key": "status",
        "label": "Record status",
        "group": "Record",
        "kind": KIND_CHOICE,
        "choices": STATUS_CHOICES,
    },
    {
        "key": "owner",
        "label": "Record owner",
        "group": "Record",
        "kind": "owner",
        "choices": (
            {"value": "me", "label": "Owned by me"},
            {"value": "other", "label": "Owned by someone else"},
            {"value": "none", "label": "No owner"},
        ),
    },
)


class _TestResource:
    """Minimal, attribute-only stand-in for a business record in Test Access."""

    def __init__(self, values: Dict[str, Any]):
        self.__dict__.update({k: v for k, v in values.items() if v is not None})


def _maybe_int(raw: Any) -> Optional[int]:
    text = "" if raw is None else str(raw).strip()
    if not text:
        return None
    try:
        return int(float(text.replace(",", "").replace("₹", "")))
    except (TypeError, ValueError):
        return None


def build_test_context(
    context: Optional[Dict[str, Any]],
    *,
    user: Any,
    seller: Any,
) -> Tuple[_TestResource, Dict[str, Any]]:
    """
    Turn the Test Access form into (resource stand-in, resolved context echo).

    Only whitelisted field names are accepted; anything else is dropped so a
    crafted request cannot build an object the evaluator would refuse to read.
    """
    from .abac_service import _DEFAULT_RESOURCE_FIELDS

    allowed = set(_DEFAULT_RESOURCE_FIELDS) | set(_get_extra_fields("ABAC_RESOURCE_FIELDS"))
    allowed |= {"branch_id", "department_id", "amount", "status", "owner_id"}

    data = context if isinstance(context, dict) else {}
    values: Dict[str, Any] = {}

    for name in sorted(allowed):
        if name not in data:
            continue
        raw = data.get(name)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            continue
        if name in ("branch_id", "department_id", "owner_id", "customer_id",
                    "salesperson_id", "warehouse_id", "seller_id"):
            parsed = _maybe_int(raw)
            if parsed is not None:
                values[name] = parsed
        elif name in ("amount", "total", "grand_total", "net_amount"):
            parsed = _maybe_int(raw)
            if parsed is not None:
                values[name] = parsed
        elif name in ("created_date", "due_date"):
            text = str(raw).strip()
            if text:
                values[name] = text
        else:
            values[name] = str(raw).strip()

    owner_choice = (data.get("owner") or "").strip().lower()
    if owner_choice == "me":
        values["owner_id"] = getattr(user, "id", None)
    elif owner_choice == "other":
        values["owner_id"] = -1
    elif owner_choice == "none":
        values.pop("owner_id", None)

    user_branch_id = _maybe_int(data.get("user_branch_id"))
    if user_branch_id is None:
        user_branch_id = getattr(user, "branch_id", None)

    resource = _TestResource(values)
    echo = {
        "record": {k: values.get(k) for k in ("branch_id", "department_id", "amount", "status", "owner_id")},
        "user_branch_id": user_branch_id,
        "owner_choice": owner_choice or "me",
        "seller_id": getattr(seller, "id", None) if seller is not None else getattr(user, "seller_id", None),
    }
    return resource, echo


# ---------------------------------------------------------------------------
# Evaluation explanation (Why? / Test Access)
# ---------------------------------------------------------------------------
def _stage(allowed: bool, label_ok: str, label_no: str, icon_ok: str, icon_no: str) -> Dict[str, Any]:
    return {
        "allowed": bool(allowed),
        "label": label_ok if allowed else label_no,
        "icon": icon_ok if allowed else icon_no,
        "tone": "success" if allowed else "danger",
    }


def explain_condition(
    cond: Dict[str, Any],
    ctx: Optional[ABACContext],
) -> Dict[str, Any]:
    """
    Human result for one condition.

    When the attribute lives on the record and no record was supplied, the
    condition is reported as "needs a record" rather than silently as failed —
    the UI must never claim a pass/fail it could not actually compute.
    """
    op = _normalize_operator((cond or {}).get("operator", ""))
    label = describe_condition(cond)

    needs_record = op in (
        "field_equals", "field_not_equals", "field_lt", "field_lte",
        "field_gt", "field_gte", "field_contains", "field_in", "field_not_in",
        "user_field_equals_object_field", "object_owner", "branch_match",
        "department_match",
    )

    # A condition that reads the record can only be answered once a record exists.
    # ``ABACContext`` alone is not enough: with ``resource=None`` every lookup
    # resolves to ``None`` and the evaluator would report a *failure* for a
    # condition nobody actually tested.  Say "needs a record" instead.
    if ctx is None or (needs_record and ctx.resource is None):
        return {
            "label": label,
            "state": "pending",
            "state_label": "Needs a record",
            "icon": "bi-question-circle",
            "detail": "Open “Test Access” and describe a record to evaluate this condition.",
        }

    actual: Any = None
    if op in ("field_equals", "field_not_equals", "field_lt", "field_lte",
              "field_gt", "field_gte", "field_contains", "field_in", "field_not_in"):
        field = cond.get("field")
        actual = ctx.resolve_field(field)
        info = field_info(field)
        kind = info["kind"]
        expected = cond.get("value")
        actual_text = _fmt_value(actual, kind, info.get("currency", "₹"))
        expected_text = (
            ", ".join(_fmt_value(v, kind, info.get("currency", "₹"))
                      for v in (expected if isinstance(expected, list) else [expected]))
            if op in ("field_in", "field_not_in")
            else _fmt_value(expected, kind, info.get("currency", "₹"))
        )
        detail = f"Actual: {actual_text} · Required: {expected_text}"
    elif op == "user_field_equals_object_field":
        actual = ctx.resolve_resource_field(cond.get("object_field"))
        detail = (
            f"Record {field_info(cond.get('object_field'))['label']} = "
            f"{actual if actual is not None else '—'} · Mine = "
            f"{ctx.resolve_user_field(cond.get('user_field'))}"
        )
    elif op == "object_owner":
        actual = getattr(ctx.resource, "owner_id", None) if ctx.resource is not None else None
        detail = f"Record owner = {actual if actual is not None else 'nobody'} · Me = {ctx.user and ctx.user.id}"
    elif op in ("branch_match", "department_match"):
        actual = (
            ctx.resolve_user_field("branch_id") if op == "branch_match"
            else ctx.resolve_user_field("department_id")
        )
        detail = f"My value = {actual if actual is not None else 'not set'}"
    elif op == "time_between":
        detail = f"Window {cond.get('start')} → {cond.get('end')}"
    else:
        detail = ""

    passed = evaluate_condition(cond, ctx)
    return {
        "label": label,
        "state": "pass" if passed else "fail",
        "state_label": "Passed" if passed else "Failed",
        "icon": "bi-check-circle-fill" if passed else "bi-x-circle-fill",
        "tone": "success" if passed else "danger",
        "detail": detail,
    }


def evaluate_access(
    user: Any,
    permission_key: str,
    *,
    resource: Any = None,
    seller: Any = None,
    seller_id: Optional[int] = None,
    targeting: Any = None,
) -> Dict[str, Any]:
    """
    The single explanation payload behind both "Why?" and "Test Access".

    Uses the Step 2C-A evaluator end to end — there is no second evaluator in
    the browser and none here either.
    """
    from saas.utils.apgs import apgs_has_permission

    key = (permission_key or "").strip()
    if not key:
        raise ValueError("permission key is required")

    if seller_id is None:
        seller_id = getattr(seller, "id", None) if seller is not None else getattr(user, "seller_id", None)

    rbac_allowed = bool(apgs_has_permission(user, key, seller_id=seller_id))
    decision = get_effective_abac_decision(
        rbac_decision="allow" if rbac_allowed else "deny",
        user=user,
        permission=key,
        resource=resource,
        seller=seller,
        seller_id=seller_id,
        targeting=targeting,
    )

    # Per-rule / per-condition detail for the active rules on this permission.
    rules = build_rules_map(user, [key], seller_id=seller_id, targeting=targeting)
    ctx: Optional[ABACContext] = None
    if resource is not None or rbac_allowed:
        ctx = ABACContext(user=user, seller=seller, resource=resource)

    applied_ids = {a.get("id") for a in decision.applied_rules if isinstance(a, dict)}
    rule_blocks = []
    condition_results = []
    for rule in rules.get(key, []):
        if not rule.is_active:
            continue
        details = [explain_condition(c, ctx) for c in (rule.conditions or [])]
        if rule.logic == LOGIC_ANY and details:
            rule_passed = any(d["state"] == "pass" for d in details)
        elif rule.logic == LOGIC_ANY:
            rule_passed = True
        else:
            rule_passed = all(d["state"] == "pass" for d in details)
        block = {
            "id": rule.id,
            "effect": rule.effect,
            "effect_label": EFFECT_LABELS.get(rule.effect, rule.effect),
            "effect_short": EFFECT_SHORT.get(rule.effect, (rule.effect or "").upper()),
            "priority": rule.priority,
            "logic_short": LOGIC_SHORT.get(rule.logic, (rule.logic or "").upper()),
            "summary": [d["label"] for d in details] or ["No conditions"],
            "conditions": details,
            "passed": rule_passed,
            "decided": rule.id in applied_ids,
            "target": _target_label(rule),
        }
        rule_blocks.append(block)
        for d in details:
            condition_results.append(d)

    active_rule_count = len([r for r in rules.get(key, []) if r.is_active])
    has_conditions = any(r.is_active and (r.conditions or []) for r in rules.get(key, []))
    passed_count = sum(1 for d in condition_results if d["state"] == "pass")
    failed_count = sum(1 for d in condition_results if d["state"] == "fail")
    pending_count = sum(1 for d in condition_results if d["state"] == "pending")

    if not rbac_allowed:
        abac_block = {
            "stage": _stage(False, "Not evaluated", "Not evaluated", "bi-dash-circle", "bi-dash-circle"),
            "summary": "Role access is already denied, so conditions are never reached.",
            "has_rules": active_rule_count > 0,
            "condition_count": sum(len(r.conditions or []) for r in rules.get(key, []) if r.is_active),
            "passed": 0,
            "failed": 0,
            "pending": 0,
            "rules": rule_blocks,
        }
        final = _stage(False, "Allowed", "Denied", "bi-check-circle-fill", "bi-x-circle-fill")
        headline = "Why is this denied?"
    elif active_rule_count == 0:
        abac_block = {
            "stage": _stage(True, "No conditions", "No conditions", "bi-dash-circle", "bi-dash-circle"),
            "summary": "No ABAC rule applies, so RBAC access is unchanged.",
            "has_rules": False,
            "condition_count": 0,
            "passed": 0,
            "failed": 0,
            "pending": 0,
            "rules": [],
        }
        final = _stage(True, "Allowed", "Denied", "bi-check-circle-fill", "bi-x-circle-fill")
        headline = "Why is this allowed?"
    else:
        ok = decision.final_decision == "allow"
        if has_conditions:
            if ok:
                summary = f"{passed_count} condition(s) passed."
            elif failed_count:
                summary = f"{failed_count} condition(s) failed."
            else:
                summary = "Conditions need a record before they can be evaluated."
        else:
            summary = decision.reason
        abac_block = {
            "stage": _stage(ok, "Conditions passed", "Conditions not satisfied",
                            "bi-check-circle-fill", "bi-x-circle-fill"),
            "summary": summary,
            "has_rules": has_conditions,
            "condition_count": sum(len(r.conditions or []) for r in rules.get(key, []) if r.is_active),
            "passed": passed_count,
            "failed": failed_count,
            "pending": pending_count,
            "rules": rule_blocks,
        }
        final = _stage(ok, "Allowed", "Denied", "bi-check-circle-fill", "bi-x-circle-fill")
        headline = "Why is this allowed?" if ok else "Why is this denied?"

    rbac_block = _stage(rbac_allowed, "Allowed", "Denied", "bi-check-circle-fill", "bi-x-circle-fill")
    rbac_block["summary"] = (
        "Role template grants this permission." if rbac_allowed
        else "No role edge and no explicit allow for this permission."
    )

    return {
        "permission_key": key,
        "headline": headline,
        "final": final,
        "stages": {"rbac": rbac_block, "abac": abac_block},
        "reason": decision.reason,
        "rule_count": active_rule_count,
    }


# ---------------------------------------------------------------------------
# Full UI payload
# ---------------------------------------------------------------------------
def build_abac_ui_payload(
    user: Any,
    seller: Any = None,
    *,
    permission_keys: Optional[Iterable[str]] = None,
    role_options: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Everything the visual ABAC UI needs, in one batched read.

    Shape:
        ``{"rules": {key: [rule, …]}, "catalog": {...}, "counters": {...},
           "context": {...}, "targets": [...]}``

    ``rules`` holds *all* applicable rules for the requested keys (active and
    disabled) so the drawer can offer Edit / Disable / Delete without ever
    issuing a per-permission request.
    """
    from .abac_service import ABACTargetingContext

    seller_id = getattr(seller, "id", None) if seller is not None else getattr(user, "seller_id", None)
    seller_label = (
        str(getattr(seller, "name", "") or f"Company #{seller_id}") if seller_id is not None else "All companies"
    )

    targeting = ABACTargetingContext.resolve(user, seller_id)
    keys = list(permission_keys or [])
    rules_map = build_rules_map(user, keys, seller_id=seller_id, targeting=targeting) if keys else {}

    rules: Dict[str, List[Dict[str, Any]]] = {}
    for key in keys:
        rules[key] = [serialize_rule(r, seller_label=seller_label) for r in rules_map.get(key, [])]

    all_rules = [r for rs in rules_map.values() for r in rs]
    active_rules = [r for r in all_rules if r.is_active]

    counters = {
        "total": len(all_rules),
        "active": len(active_rules),
        "disabled": len(all_rules) - len(active_rules),
        "allow": sum(1 for r in active_rules if r.effect == EFFECT_ALLOW),
        "deny": sum(1 for r in active_rules if r.effect == EFFECT_DENY),
        "permissions_with_conditions": len(
            {k for k, rs in rules_map.items() if any(r.is_active and r.conditions for r in rs)}
        ),
        "permissions_touched": len({k for k, rs in rules_map.items() if rs}),
        "conditions": sum(len(r.conditions or []) for r in active_rules),
    }

    targets = [
        {
            "value": "user",
            "label": "This user only",
            "help": "The rule applies only to the user being managed.",
        },
        {
            "value": "role",
            "label": "Anyone holding a role",
            "help": "The rule applies to every user holding the chosen role.",
        },
        {
            "value": "company",
            "label": "Everyone in this company",
            "help": "The rule applies to every user in this company scope.",
        },
    ]

    return {
        "user_id": getattr(user, "id", None),
        "seller_id": seller_id,
        "seller_label": seller_label,
        "rules": rules,
        "catalog": build_catalog_payload(),
        "counters": counters,
        "targets": targets,
        "roles": list(role_options or []),
        "context": {
            "user_id": getattr(user, "id", None),
            "user_branch_id": getattr(user, "branch_id", None),
            "user_department_id": getattr(user, "department_id", None),
            "fields": [dict(f) for f in TEST_CONTEXT_FIELDS],
        },
        "priority_help": (
            "Higher priority rules are evaluated before lower priority rules. "
            "Explicit deny remains authoritative according to the ABAC precedence contract."
        ),
    }


def duplicate_rule_draft(rule: ABACRule, *, seller_label: str = "") -> Dict[str, Any]:
    """
    An **unsaved** copy of a rule, for the "Duplicate" button.

    The draft is returned to the browser only.  Nothing is written to the
    database: the admin must press "Save Rule" (or "Add to rule") explicitly, so a
    duplicate can never be created silently.
    """
    visual = serialize_rule(rule, seller_label=seller_label)
    draft = dict(visual)
    draft["id"] = None
    draft["is_draft"] = True
    draft["draft_of"] = rule.id
    draft["priority"] = (rule.priority or 100)
    return draft
