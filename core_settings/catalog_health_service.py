"""
Universal Catalog Health and Audit Service for JaisTech ERP / Billentra (Phase 13D-2).

Provides read-only inspection of translation catalogs, PO/MO verification,
untranslated string metrics, and translation governance tracking without
modifying catalog contents or overwriting approved terms.
"""

import os
from pathlib import Path
from typing import Dict, Any, List
from django.conf import settings
from core_settings.language_registry import get_registered_language, get_all_registered_languages


def inspect_catalog_health(lang_code: str) -> Dict[str, Any]:
    """
    Inspects physical PO and MO files for a specific language code.
    Returns health statistics including message count, compiled status, and timestamps.
    """
    clean_code = str(lang_code).strip().split("-")[0].lower()
    meta = get_registered_language(clean_code)
    locale_paths = getattr(settings, "LOCALE_PATHS", [settings.BASE_DIR / "locale"])

    po_path = None
    mo_path = None

    for base in locale_paths:
        candidate_po = Path(base) / clean_code / "LC_MESSAGES" / "django.po"
        candidate_mo = Path(base) / clean_code / "LC_MESSAGES" / "django.mo"
        if candidate_po.exists():
            po_path = candidate_po
        if candidate_mo.exists():
            mo_path = candidate_mo

    po_exists = bool(po_path and po_path.exists())
    mo_exists = bool(mo_path and mo_path.exists())

    total_msgid = 0
    empty_msgstr = 0
    fuzzy_count = 0

    if po_exists:
        try:
            with open(po_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
                for line in lines:
                    line_s = line.strip()
                    if line_s.startswith("msgid ") and line_s != 'msgid ""':
                        total_msgid += 1
                    elif line_s == 'msgstr ""':
                        empty_msgstr += 1
                    elif line_s.startswith("#,") and "fuzzy" in line_s:
                        fuzzy_count += 1
        except Exception:
            pass

    translated_count = max(0, total_msgid - empty_msgstr)

    return {
        "language_code": clean_code,
        "name": meta.name if meta else clean_code,
        "enabled": meta.enabled if meta else False,
        "direction": meta.direction if meta else "ltr",
        "po_file_exists": po_exists,
        "mo_file_exists": mo_exists,
        "po_path": str(po_path) if po_path else None,
        "mo_path": str(mo_path) if mo_path else None,
        "total_strings": total_msgid,
        "translated_strings": translated_count,
        "untranslated_strings": empty_msgstr,
        "fuzzy_strings": fuzzy_count,
        "is_compiled": mo_exists and (po_path.stat().st_mtime <= mo_path.stat().st_mtime if po_exists else True),
        "approval_status": meta.translation_approval_status if meta else "untested",
        "fallback_language": meta.fallback_language if meta else "en",
    }


def get_all_catalog_health() -> List[Dict[str, Any]]:
    """Inspects catalog health for all registered languages."""
    return [inspect_catalog_health(lang.code) for lang in get_all_registered_languages()]

