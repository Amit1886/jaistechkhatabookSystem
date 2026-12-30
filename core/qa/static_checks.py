"""
Phase 13C: Static Asset & Script Integrity Checker.
Validates existence of referenced CSS/JS files and checks static collection integrity.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Set
from django.conf import settings
from django.contrib.staticfiles import finders

from core.qa.frontend_engine import FrontendQAResult, QACheckStatus


def audit_static_assets() -> FrontendQAResult:
    """
    Audits static files referenced in base templates and critical stylesheets.
    """
    base_css_assets = [
        "css/dashboard.css",
        "css/sidebar.css",
        "css/unified-theme.css",
        "css/master_ui_system.css",
        "css/ds_system.css",
        "css/global_page_header.css",
        "css/rtl_foundation.css",
        "css/calendar.css",
    ]
    
    base_js_assets = [
        "js/dashboard.js",
        "js/sidebar.js",
        "js/enterprise_evolution.js",
        "js/unified-layout.js",
        "js/master_keyboard_nav.js",
        "js/master_list_table.js",
        "js/universal_permission_runtime.js",
    ]

    total_checked = len(base_css_assets) + len(base_js_assets)
    found_count = 0
    missing: List[str] = []

    for rel_path in base_css_assets + base_js_assets:
        result = finders.find(rel_path)
        if result:
            found_count += 1
        else:
            # Fallback check directly in STATICFILES_DIRS or static/
            static_dir = Path(settings.BASE_DIR) / 'static'
            if (static_dir / rel_path).exists():
                found_count += 1
            else:
                missing.append(rel_path)

    status = QACheckStatus.PASS if len(missing) == 0 else QACheckStatus.FAIL

    return FrontendQAResult(
        check_id="FQA-02-STATIC-ASSETS",
        name="Static Asset & Script Existence Audit",
        status=status,
        total_audited=total_checked,
        passed_count=found_count,
        failed_count=len(missing),
        details={
            "missing_assets": missing,
            "checked_assets_count": total_checked
        }
    )
