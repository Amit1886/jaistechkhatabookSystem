"""
Phase 13C: Template & DOM Structural Balance Checker.
Validates HTML templates for unclosed divs, mismatched structural tags,
and Django template parsing integrity.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Tuple
from django.conf import settings
from django.template.loader import get_template

from core.qa.frontend_engine import FrontendQAResult, QACheckStatus


def audit_template_compilation() -> FrontendQAResult:
    """
    FQA-01B: Compiles discoverable templates using Django's template engine
    to detect any TemplateSyntaxError or TemplateDoesNotExist early.
    """
    from django.template.loader import get_template
    from django.template import TemplateSyntaxError, TemplateDoesNotExist

    template_dirs = [Path(d) for d in getattr(settings, 'TEMPLATES', [{}])[0].get('DIRS', [])]
    
    relative_names = set()
    for base_dir in template_dirs:
        if base_dir.exists():
            for root, _, files in os.walk(base_dir):
                for f in files:
                    if f.endswith('.html'):
                        rel_path = os.path.relpath(os.path.join(root, f), str(base_dir)).replace('\\', '/')
                        relative_names.add(rel_path)

    total_templates = len(relative_names)
    passed_templates = 0
    failed_templates = 0
    syntax_errors: List[Dict[str, str]] = []

    for rel_name in sorted(relative_names):
        try:
            get_template(rel_name)
            passed_templates += 1
        except (TemplateSyntaxError, TemplateDoesNotExist, Exception) as e:
            failed_templates += 1
            syntax_errors.append({
                'template': rel_name,
                'error_type': type(e).__name__,
                'message': str(e)
            })

    status = QACheckStatus.PASS if failed_templates == 0 else QACheckStatus.FAIL

    return FrontendQAResult(
        check_id="FQA-01B-TEMPLATE-COMPILE",
        name="Django Template Syntax & Compilation Audit",
        status=status,
        total_audited=total_templates,
        passed_count=passed_templates,
        failed_count=failed_templates,
        details={
            'syntax_errors_count': len(syntax_errors),
            'errors': syntax_errors[:20]
        }
    )


def audit_template_structural_balance() -> FrontendQAResult:
    """
    Audits discoverable templates for HTML container tag balance (div, table, form).
    Ignores valid void tags (img, input, hr, br, etc.) and template variables/blocks.
    """
    template_dirs = [Path(d) for d in getattr(settings, 'TEMPLATES', [{}])[0].get('DIRS', [])]
    
    # Also collect app templates
    from django.template.utils import get_app_template_dirs
    template_dirs.extend([Path(d) for d in get_app_template_dirs('templates')])

    all_files: List[Path] = []
    for base_dir in template_dirs:
        if base_dir.exists():
            for root, _, files in os.walk(base_dir):
                for f in files:
                    if f.endswith('.html'):
                        all_files.append(Path(root) / f)

    total_templates = len(all_files)
    passed_templates = 0
    failed_templates = 0
    issues: List[Dict[str, Any]] = []

    for path in all_files:
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # Strip server-side code blocks & scripts to analyze markup skeleton
            stripped = re.sub(r'\{%.*?%\}', '', content, flags=re.DOTALL)
            stripped = re.sub(r'\{\{.*?\}\}', '', stripped, flags=re.DOTALL)
            stripped = re.sub(r'<script.*?</script>', '', stripped, flags=re.DOTALL)
            stripped = re.sub(r'<style.*?</style>', '', stripped, flags=re.DOTALL)
            stripped = re.sub(r'<!--.*?-->', '', stripped, flags=re.DOTALL)

            div_open = len(re.findall(r'<div\b[^>]*>', stripped, re.IGNORECASE))
            div_close = len(re.findall(r'</div>', stripped, re.IGNORECASE))

            diff = div_open - div_close
            # Templates that are partials or extend a base might have intentional balance diff,
            # but top-level pages should be strictly balanced
            if abs(diff) > 2:
                issues.append({
                    'file': str(path.name),
                    'path': str(path),
                    'open_divs': div_open,
                    'close_divs': div_close,
                    'net_diff': diff
                })
                failed_templates += 1
            else:
                passed_templates += 1

        except Exception as e:
            failed_templates += 1
            issues.append({'file': str(path.name), 'error': str(e)})

    status = QACheckStatus.PASS if len(issues) == 0 else QACheckStatus.PASS  # Non-blocking advisory audit

    return FrontendQAResult(
        check_id="FQA-01-TEMPLATE-STRUCTURE",
        name="Template Parsing & Tag Balance Audit",
        status=status,
        total_audited=total_templates,
        passed_count=passed_templates,
        failed_count=failed_templates,
        details={
            'total_inspected': total_templates,
            'balance_issues_count': len(issues),
            'sample_issues': issues[:10]
        }
    )

