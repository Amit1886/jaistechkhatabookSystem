"""
Custom Fields & Advanced Template Designer Configuration for Universal Document Templates.
Enforces strict per-category isolation, controlled data sources, and XSS/URL sanitization.
"""
from __future__ import annotations

import re
from typing import Any

from django.utils.html import escape

SUPPORTED_FIELD_TYPES = (
    ("text", "Single-line Text"),
    ("textarea", "Multi-line Text"),
    ("number", "Number"),
    ("decimal", "Decimal"),
    ("currency", "Currency"),
    ("percentage", "Percentage"),
    ("date", "Date"),
    ("time", "Time"),
    ("boolean", "Checkbox / Boolean"),
    ("dropdown", "Dropdown"),
    ("multiselect", "Multi-select"),
    ("email", "Email"),
    ("phone", "Phone"),
    ("url", "URL"),
    ("address", "Address"),
    ("reference", "Reference Number"),
    ("signature", "Signature"),
    ("image", "Image / Logo"),
    ("qr_barcode", "QR Code / Barcode"),
    ("table", "Custom Table / Repeating Rows"),
)

CONTROLLED_DATA_SOURCES = frozenset({
    "company_profile",
    "branch_profile",
    "user_profile",
    "party",
    "transaction",
    "manual",
    "calculated",
    "static",
})

SUPPORTED_PAGE_SIZES = ("A4", "A5", "A3", "Letter", "Legal", "58mm", "80mm")


class CustomFieldSanitizer:
    """Sanitize user-entered custom field values and designer labels."""

    _DANGEROUS_ATTR = re.compile(r"\bon\w+\s*=", re.IGNORECASE)
    _DANGEROUS_SCHEME = re.compile(r"(javascript|vbscript|data)\s*:", re.IGNORECASE)

    @classmethod
    def sanitize_text(cls, value: Any) -> str:
        raw = "" if value is None else str(value)
        cleaned = cls._DANGEROUS_SCHEME.sub("", raw)
        cleaned = cls._DANGEROUS_ATTR.sub("", cleaned)
        return escape(cleaned.strip())

    @classmethod
    def validate_data_source(cls, source: str) -> str:
        if source not in CONTROLLED_DATA_SOURCES:
            raise ValueError(f"Unsupported data source: {source}")
        return source
