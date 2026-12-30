from __future__ import annotations

import json
from typing import Any, Dict
from core.page_registry import page_registry, resolve_page_shell, APPROVED_PORTAL_SHELLS, PORTAL_CORE_ERP
from core.access_policy import evaluate_page_access

def page_runtime_context(request) -> Dict[str, Any]:
    """
    Exposes canonical page definition, approved portal shell, and authorized
    action permissions to every rendered template and client script.
    Enforces that templates and frontend engines have immediate, synchronized
    access to the authoritative backend permission decisions.
    """
    resolver_match = getattr(request, "resolver_match", None)
    url_name = resolver_match.view_name if resolver_match else ""
    page_def = page_registry.get_by_url_name(url_name) if url_name else None

    resolved_shell = resolve_page_shell(request, page_def) if page_def else APPROVED_PORTAL_SHELLS[PORTAL_CORE_ERP]

    user = getattr(request, "user", None)
    is_authenticated = bool(user and getattr(user, "is_authenticated", False))
    is_staff = bool(user and getattr(user, "is_staff", False))
    is_superuser = bool(user and getattr(user, "is_superuser", False))

    # Compute allowed actions for current page
    allowed_actions: Dict[str, bool] = {}
    if page_def and is_authenticated:
        for action in getattr(page_def, "supported_actions", ("view", "create", "edit", "delete", "export", "print", "approve")):
            if is_superuser or is_staff:
                allowed_actions[action] = True
            else:
                # Check action specific node (e.g. billing_edit, billing_delete)
                action_node = f"{page_def.module_key}_{action}"
                action_node_rev = f"{action}_{page_def.module_key}"
                # View permission uses required_permission fallback
                if action == "view" and page_def.required_permission:
                    allowed_actions["view"] = evaluate_page_access(user, page_def.required_permission, request=request)
                else:
                    allowed_actions[action] = (
                        evaluate_page_access(user, action_node, request=request)
                        or evaluate_page_access(user, action_node_rev, request=request)
                    )

    # Permission version token for reactive client cache invalidation
    try:
        from saas.utils.apgs import _get_version
        permission_version = _get_version(f"u{user.id}") if (is_authenticated and hasattr(user, "id")) else 1
    except Exception:
        permission_version = 1

    permission_context_dict = {
        "user_id": getattr(user, "id", None) if is_authenticated else None,
        "is_authenticated": is_authenticated,
        "is_staff": is_staff,
        "is_superuser": is_superuser,
        "portal_type": page_def.portal_type if page_def else PORTAL_CORE_ERP,
        "page_key": page_def.page_key if page_def else "",
        "module_key": page_def.module_key if page_def else "",
        "allowed_actions": allowed_actions,
        "permission_version": permission_version,
    }

    return {
        "current_page_def": page_def,
        "resolved_portal_shell": resolved_shell,
        "is_registered_page": page_def is not None,
        "page_portal_type": page_def.portal_type if page_def else PORTAL_CORE_ERP,
        "page_allowed_actions": allowed_actions,
        "permission_context_json": json.dumps(permission_context_dict),
    }

