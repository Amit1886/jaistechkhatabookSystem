from typing import Dict, FrozenSet, Optional

ROLE_DEFAULTS: Dict[str, FrozenSet[str]] = {
    "owner": frozenset({"view", "create", "edit", "delete", "approve", "export"}),
    "manager": frozenset({"view", "create", "edit", "approve", "export"}),
    "accountant": frozenset({"view", "create", "edit", "export"}),
    "sales": frozenset({"view", "create", "edit"}),
    "inventory": frozenset({"view", "create", "edit"}),
    "staff": frozenset({"view"}),
}

ALL_PERMISSIONS = ("view", "create", "edit", "delete", "approve", "export")


def get_effective_permissions(role: str, custom_overrides: Optional[Dict[str, bool]] = None) -> FrozenSet[str]:
    base = set(ROLE_DEFAULTS.get((role or "staff").lower(), ROLE_DEFAULTS["staff"]))
    if custom_overrides:
        for perm, allowed in custom_overrides.items():
            if perm in ALL_PERMISSIONS:
                if allowed:
                    base.add(perm)
                else:
                    base.discard(perm)
    return frozenset(base)


def can_manage_branch(*, user, branch_id: int, branch_owner_map: Dict[int, int], company_admin_ids: FrozenSet[int]) -> bool:
    if getattr(user, "is_superuser", False):
        return True
    if user.id in company_admin_ids:
        return True
    return branch_owner_map.get(branch_id) == user.id


def get_user_effective_branch_permissions(user, branch_id: Optional[int] = None) -> FrozenSet[str]:
    if getattr(user, "is_superuser", False):
        return frozenset(ALL_PERMISSIONS)
    from core_settings.models import BranchRoleAssignment
    qs = BranchRoleAssignment.objects.filter(user=user)
    if branch_id is not None:
        qs = qs.filter(branch_id=branch_id)
    assignment = qs.order_by("-updated_at").first()
    if not assignment:
        return frozenset()
    return get_effective_permissions(assignment.role, assignment.custom_permissions)
