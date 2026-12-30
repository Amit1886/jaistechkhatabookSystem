"""
Phase 13C: Universal Frontend QA Central Runner.
Runs all modular frontend checks and returns a structured summary.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from core.qa.frontend_engine import FrontendQAResult, QACheckStatus
from core.qa.template_checks import audit_template_structural_balance, audit_template_compilation
from core.qa.static_checks import audit_static_assets
from core.qa.localization_checks import audit_localization_infrastructure
from core.qa.portal_checks import audit_multi_portal_shells

logger = logging.getLogger(__name__)


def run_all_frontend_qa_checks() -> Dict[str, Any]:
    """
    Executes the suite of Frontend QA checks:
    1. Template compilation & syntax
    2. Template structural balance
    3. Static asset availability
    4. Localization infrastructure & runtime
    5. Multi-portal shell resolution
    """
    checks: List[FrontendQAResult] = []

    # 1. Template Compilation Check
    try:
        checks.append(audit_template_compilation())
    except Exception as e:
        logger.exception("Template compilation QA check failed")
        checks.append(FrontendQAResult(
            check_id="FQA-01B-TEMPLATE-COMPILE",
            name="Template Compilation Audit",
            status=QACheckStatus.FAIL,
            total_audited=0,
            passed_count=0,
            failed_count=1,
            details={},
            error_message=str(e)
        ))

    # 2. Template Structure Check
    try:
        checks.append(audit_template_structural_balance())
    except Exception as e:
        logger.exception("Template QA check failed")
        checks.append(FrontendQAResult(
            check_id="FQA-01-TEMPLATE-STRUCTURE",
            name="Template Structure Audit",
            status=QACheckStatus.FAIL,
            total_audited=0,
            passed_count=0,
            failed_count=1,
            details={},
            error_message=str(e)
        ))

    # 2. Static Asset Check
    try:
        checks.append(audit_static_assets())
    except Exception as e:
        logger.exception("Static Asset QA check failed")
        checks.append(FrontendQAResult(
            check_id="FQA-02-STATIC-ASSETS",
            name="Static Asset Audit",
            status=QACheckStatus.FAIL,
            total_audited=0,
            passed_count=0,
            failed_count=1,
            details={},
            error_message=str(e)
        ))

    # 3. Localization Infrastructure Check
    try:
        checks.append(audit_localization_infrastructure())
    except Exception as e:
        logger.exception("Localization QA check failed")
        checks.append(FrontendQAResult(
            check_id="FQA-04-LOCALIZATION-INFRA",
            name="Localization Infrastructure Audit",
            status=QACheckStatus.FAIL,
            total_audited=0,
            passed_count=0,
            failed_count=1,
            details={},
            error_message=str(e)
        ))

    # 4. Portal Shells Check
    try:
        checks.append(audit_multi_portal_shells())
    except Exception as e:
        logger.exception("Portal Shell QA check failed")
        checks.append(FrontendQAResult(
            check_id="FQA-05-PORTAL-SHELLS",
            name="Portal Shell Resolution Audit",
            status=QACheckStatus.FAIL,
            total_audited=0,
            passed_count=0,
            failed_count=1,
            details={},
            error_message=str(e)
        ))

    passed = sum(1 for c in checks if c.status == QACheckStatus.PASS)
    failed = sum(1 for c in checks if c.status == QACheckStatus.FAIL)

    return {
        "total_checks": len(checks),
        "passed": passed,
        "failed": failed,
        "all_passed": failed == 0,
        "results": [c.to_dict() for c in checks]
    }

