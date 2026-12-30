#!/usr/bin/env python
"""
Phase 13D-14: Universal CI / Development Localization Quality Gate Tool
Usage:
    python scripts/phase13d14_ci_check.py [--all] [--staged] [--phase13d13] [file_paths...]
"""

import os
import sys
import re
import argparse
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    'archive', '.venv', 'build', 'dist', 'flutter_offline_billing_app',
    'node_modules', '.git', 'staticfiles', 'collected_static',
    'brain', '.system_generated'
}

TRANSLATABLE_PATTERN = re.compile(
    r'<(h[1-6]|button|label|th|p|span|a|div|small|strong|em)\b[^>]*>([^<>{%]+)<\/\1>',
    re.IGNORECASE
)

ALERT_PATTERN = re.compile(r'\b(alert|confirm)\s*\(\s*(["\'])(.*?)\2\s*\)')

def check_template(filepath: Path):
    findings = []
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception as e:
        return [f"Unable to read file: {e}"]

    has_i18n = bool(re.search(r'\{%\s*load\s+[^%]*\bi18n\b[^%]*%\}', content))
    lines = content.splitlines()
    for idx, line in enumerate(lines, 1):
        if '{%' in line and '%}' in line and 'trans' in line:
            continue
        if '<script' in line or '</script>' in line:
            continue

        for m in TRANSLATABLE_PATTERN.finditer(line):
            tag = m.group(1).lower()
            text = m.group(2).strip()
            if re.search(r'[A-Za-z]{2,}', text) and not text.startswith('{{') and not text.startswith('{%'):
                if not has_i18n:
                    findings.append({
                        "line": idx,
                        "type": "MISSING_I18N_LOAD",
                        "text": text,
                        "suggested": f'Add {{% load i18n %}} at top and wrap with {{% trans "{text}" %}}'
                    })
                else:
                    findings.append({
                        "line": idx,
                        "type": "UNTRANSLATED_STATIC_STRING",
                        "text": text,
                        "suggested": f'{{% trans "{text}" %}}'
                    })
    return findings

def check_javascript(filepath: Path):
    findings = []
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception as e:
        return [f"Unable to read file: {e}"]

    lines = content.splitlines()
    for idx, line in enumerate(lines, 1):
        if '//' in line and line.strip().startswith('//'):
            continue
        for m in ALERT_PATTERN.finditer(line):
            fn = m.group(1)
            msg = m.group(3).strip()
            if re.search(r'[A-Za-z]{2,}', msg):
                findings.append({
                    "line": idx,
                    "type": f"UNLOCALIZED_{fn.upper()}",
                    "text": msg,
                    "suggested": f'gettext("{msg}")'
                })
    return findings

def main():
    parser = argparse.ArgumentParser(description="Universal Localization Quality Gate")
    parser.add_argument('--all', action='store_true', help="Scan all templates and JS")
    parser.add_argument('--phase13d13', action='store_true', help="Scan the 19 Phase 13D-13 verified templates")
    parser.add_argument('files', nargs='*', help="Specific files to scan")
    args = parser.parse_args()

    print("=" * 70)
    print("UNIVERSAL LOCALIZATION QUALITY GATE — CI / LOCAL CHECK")
    print("=" * 70)

    if args.phase13d13 or (not args.all and not args.files):
        print("Checking Phase 13D-13 verified templates baseline...")
        sys.path.insert(0, str(BASE_DIR / 'scripts'))
        from phase13d14_verify_phase0 import remediated_19
        target_files = [BASE_DIR / t for t in remediated_19]
    elif args.files:
        target_files = [BASE_DIR / f for f in args.files]
    else:
        # Full scan
        target_files = []
        for root, dirs, files in os.walk(BASE_DIR):
            dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
            for f in files:
                if f.endswith('.html') or f.endswith('.js'):
                    target_files.append(Path(root) / f)

    print(f"Scanning {len(target_files)} target file(s)...")
    total_issues = 0
    passed_count = 0

    for tf in target_files:
        if not tf.exists():
            continue
        try:
            rel = tf.relative_to(BASE_DIR)
        except ValueError:
            rel = tf

        if tf.suffix == '.html':
            issues = check_template(tf)
        elif tf.suffix == '.js':
            issues = check_javascript(tf)
        else:
            continue

        if issues:
            print(f"\n[FAIL ✗] {rel}")
            for iss in issues:
                total_issues += 1
                if isinstance(iss, dict):
                    print(f"  Line {iss['line']}: [{iss['type']}] \"{iss['text']}\"")
                    print(f"    Suggested fix: {iss['suggested']}")
                else:
                    print(f"  {iss}")
        else:
            passed_count += 1
            print(f"[PASS ✓] {rel}")

    print("\n" + "=" * 70)
    if total_issues == 0:
        print(f"RESULT: ALL {passed_count} TARGET FILES PASSED LOCALIZATION GATE (0 ISSUES)")
        print("=" * 70)
        sys.exit(0)
    else:
        print(f"RESULT: {passed_count} PASSED, FAILED ON {len(target_files) - passed_count} FILES WITH {total_issues} ISSUE(S)")
        print("=" * 70)
        sys.exit(1)

if __name__ == '__main__':
    main()
