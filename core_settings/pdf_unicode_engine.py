"""
Universal Indic Font and Production PDF Unicode Engine for JaisTech ERP / Billentra.

Provides a unified font registration and rendering pipeline for:
- Pure ReportLab Platypus invoice & report generation with Unicode Indic font embedding
- xhtml2pdf HTML-to-PDF rendering with font path injection
- Universal script coverage: Devanagari (Hindi, Marathi, Sanskrit, Nepali, Konkani, Maithili, Bodo, Dogri),
  Bengali, Gujarati, Gurmukhi, Tamil, Telugu, Kannada, Malayalam, Odia.
- Zero reliance on hardcoded OS absolute paths in client views.
"""

import os
from typing import Optional, Dict, Any
from pathlib import Path
from django.conf import settings
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

STATIC_FONTS_DIR = Path(getattr(settings, "BASE_DIR", Path(__file__).resolve().parent.parent)) / "static" / "fonts"

_FONTS_REGISTERED = False


def register_unicode_fonts() -> bool:
    """
    Registers portable Unicode TrueType/OpenType font assets with ReportLab.
    Ensures complex Indic scripts and Rupee symbol render without font errors.
    """
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return True

    # Primary font: portable static fonts asset
    font_path = STATIC_FONTS_DIR / "UniversalIndic.ttc"
    if not font_path.exists():
        # Fallback to system font if available
        win_font = Path("C:/Windows/Fonts/Nirmala.ttc")
        if win_font.exists():
            font_path = win_font

    if font_path.exists():
        try:
            pdfmetrics.registerFont(TTFont("UniversalIndic", str(font_path), subfontIndex=0))
            bold_font = STATIC_FONTS_DIR / "UniversalIndic-Bold.ttf"
            if bold_font.exists():
                pdfmetrics.registerFont(TTFont("UniversalIndic-Bold", str(bold_font)))
            else:
                pdfmetrics.registerFont(TTFont("UniversalIndic-Bold", str(font_path), subfontIndex=0))
            _FONTS_REGISTERED = True
            return True
        except Exception as e:
            return False
    return False


def get_indic_font_name() -> str:
    """Returns the registered Indic font name or fallback to Helvetica."""
    if register_unicode_fonts():
        return "UniversalIndic"
    return "Helvetica"


def get_indic_font_bold_name() -> str:
    """Returns the registered Indic bold font name or fallback to Helvetica-Bold."""
    if register_unicode_fonts():
        return "UniversalIndic-Bold"
    return "Helvetica-Bold"


def get_static_font_css(for_browser: bool = False) -> str:
    """
    Returns @font-face CSS block for HTML templates (browser static URL or xhtml2pdf filesystem path).
    """
    font_path = STATIC_FONTS_DIR / "UniversalIndic.ttc"
    if font_path.exists():
        if for_browser:
            font_url = "/static/fonts/UniversalIndic.ttc#0"
        else:
            font_url = str(font_path).replace("\\", "/") + "#0"
        return f"""
        @font-face {{
            font-family: 'UniversalIndic';
            src: url('{font_url}');
        }}
        body, table, th, td, p, h1, h2, h3, h4, h5, h6 {{
            font-family: 'UniversalIndic', sans-serif;
        }}
        """
    return ""

