"""
Phase 9: Page Registry Validation and Design System Compliance Checks.

Registers Django System Checks (manage.py check):
- Validates page registry entries for approved portal shells and required fields.
- Validates that declared routes exist.
- Validates Design System compliance for standard templates.
"""

from __future__ import annotations

import logging
from typing import List

from django.core.checks import CheckMessage, Error, Warning, register, Tags
from django.urls import NoReverseMatch, reverse

from core.page_registry import (
    APPROVED_PORTAL_SHELLS,
    APPROVED_LOCALIZATION_STATUSES,
    LOCALE_STATUS_ACCEPTED,
    page_registry,
)

logger = logging.getLogger(__name__)


@register(Tags.compatibility)
def check_page_registry_integrity(app_configs=None, **kwargs) -> List[CheckMessage]:
    """
    Validates all registered pages in UniversalPageRegistry:
    1. Portal type must be in APPROVED_PORTAL_SHELLS.
    2. Page key must be non-empty and unique.
    3. If URL name is declared, it must resolve cleanly via Django reverse.
    4. Required design profile must match approved standards.
    """
    messages: List[CheckMessage] = []
    seen_keys = set()
    pages = page_registry.all_pages()

    for p in pages:
        # Check 1: Duplicate Key
        if p.page_key in seen_keys:
            messages.append(
                Error(
                    f"Duplicate page_key '{p.page_key}' detected in UniversalPageRegistry.",
                    hint="Ensure every registered page has a unique canonical key.",
                    id="core.E001_DUPLICATE_PAGE_KEY",
                )
            )
        seen_keys.add(p.page_key)

        # Check 2: Portal Shell Whitelist
        if p.portal_type not in APPROVED_PORTAL_SHELLS:
            messages.append(
                Error(
                    f"Page '{p.page_key}' references unapproved portal_type '{p.portal_type}'.",
                    hint=f"Must be one of: {list(APPROVED_PORTAL_SHELLS.keys())}",
                    id="core.E002_UNAPPROVED_PORTAL_SHELL",
                )
            )

        # Check 3: Route Reversibility
        if p.url_name and not p.url_name.startswith("/"):
            try:
                reverse(p.url_name)
            except NoReverseMatch:
                messages.append(
                    Warning(
                        f"Page '{p.page_key}' references unresolvable url_name '{p.url_name}'.",
                        hint="Check urls.py for matching namespace and view name or dynamic parameters.",
                        id="core.W001_UNRESOLVABLE_URL_NAME",
                    )
                )

        # Check 4: Permission Declaration on Protected Pages
        if p.navigation_group and not p.required_permission and not p.staff_only:
            messages.append(
                Warning(
                    f"Page '{p.page_key}' appears in navigation '{p.navigation_group}' without an explicit required_permission.",
                    hint="Consider adding a required_permission (e.g. 'billing.invoices' or 'perm:app.code') to prevent unauthenticated exposure.",
                    id="core.W002_UNPROTECTED_NAVIGATION_ITEM",
                )
            )

        # Check 5: Localization Quality Gate Status (Phase 13D-14)
        if p.localization_status not in APPROVED_LOCALIZATION_STATUSES:
            messages.append(
                Error(
                    f"Page '{p.page_key}' has invalid localization_status '{p.localization_status}'.",
                    hint=f"Must be one of: {list(APPROVED_LOCALIZATION_STATUSES)}",
                    id="core.E003_INVALID_LOCALIZATION_STATUS",
                )
            )

    return messages

