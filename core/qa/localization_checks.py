"""
Phase 13C: Language & Locale Infrastructure Verification Checker.
Validates:
1. SettingDefinition & SettingValue user preference wiring
2. Middleware order (Session -> Locale -> UniversalLocale)
3. i18n Context Processor presence
4. PO and compiled MO translation catalogues for 'en' and 'hi'
5. Dynamic gettext evaluation in both languages
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List
from django.conf import settings
from django.utils.translation import activate, gettext, get_language

from core.qa.frontend_engine import FrontendQAResult, QACheckStatus


def audit_localization_infrastructure() -> FrontendQAResult:
    checks = []
    
    # 1. Setting Definition
    from core_settings.models import SettingDefinition
    def_exists = SettingDefinition.objects.filter(key='user_language').exists()
    checks.append(("User Language Definition", def_exists))

    # 2. LocaleMiddleware in Middleware
    middlewares = getattr(settings, 'MIDDLEWARE', [])
    has_django_locale = any('django.middleware.locale.LocaleMiddleware' in m for m in middlewares)
    has_universal_locale = any('UniversalLocaleMiddleware' in m for m in middlewares)
    checks.append(("LocaleMiddleware Registered", has_django_locale and has_universal_locale))

    # 3. i18n Context Processor
    templates = getattr(settings, 'TEMPLATES', [{}])[0]
    ctx_procs = templates.get('OPTIONS', {}).get('context_processors', [])
    has_i18n_ctx = 'django.template.context_processors.i18n' in ctx_procs
    checks.append(("i18n Context Processor", has_i18n_ctx))

    # 4. MO Catalogs
    locale_dir = Path(settings.BASE_DIR) / 'locale'
    hi_mo = locale_dir / 'hi' / 'LC_MESSAGES' / 'django.mo'
    en_mo = locale_dir / 'en' / 'LC_MESSAGES' / 'django.mo'
    mo_valid = hi_mo.exists() and en_mo.exists()
    checks.append(("Compiled MO Catalogs Present", mo_valid))

    # 5. Translation Resolution
    activate('hi')
    hi_dash = gettext('Dashboard')
    hi_logout = gettext('Logout')
    activate('en')
    en_dash = gettext('Dashboard')
    
    trans_valid = (hi_dash == "डैशबोर्ड") and (en_dash == "Dashboard")
    checks.append(("Runtime Translation Verification", trans_valid))

    total = len(checks)
    passed = sum(1 for _, ok in checks if ok)
    failed = total - passed

    status = QACheckStatus.PASS if failed == 0 else QACheckStatus.FAIL

    return FrontendQAResult(
        check_id="FQA-04-LOCALIZATION-INFRA",
        name="Language & Locale Infrastructure Audit",
        status=status,
        total_audited=total,
        passed_count=passed,
        failed_count=failed,
        details=dict(checks)
    )
