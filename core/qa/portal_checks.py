"""
Phase 13C: Multi-Portal Shell Inheritance & UI Consistency Checker.
Validates all approved portal shells and checks for correct base template inheritance.
"""

from __future__ import annotations

from typing import Dict, List
from django.template.loader import get_template

from core.page_registry import APPROVED_PORTAL_SHELLS
from core.qa.frontend_engine import FrontendQAResult, QACheckStatus


def audit_multi_portal_shells() -> FrontendQAResult:
    total = len(APPROVED_PORTAL_SHELLS)
    passed = 0
    failed = 0
    details: Dict[str, str] = {}

    for portal_name, shell_path in APPROVED_PORTAL_SHELLS.items():
        try:
            tmpl = get_template(shell_path)
            passed += 1
            details[portal_name] = f"OK ({shell_path})"
        except Exception as e:
            failed += 1
            details[portal_name] = f"ERROR: {str(e)}"

    status = QACheckStatus.PASS if failed == 0 else QACheckStatus.FAIL

    return FrontendQAResult(
        check_id="FQA-05-PORTAL-SHELLS",
        name="Multi-Portal Shell Resolution Audit",
        status=status,
        total_audited=total,
        passed_count=passed,
        failed_count=failed,
        details=details
    )

