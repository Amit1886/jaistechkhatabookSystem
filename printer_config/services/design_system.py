"""Global Enterprise Document Design System tokens and display-only locale profiles."""

from datetime import date, datetime
from decimal import Decimal

DESIGN_TOKENS = {
    "colors": {
        "primary": "#4953CF",
        "secondary": "#1E293B",
        "accent": "#0F766E",
        "surface": "#FFFFFF",
        "muted": "#64748B",
        "border": "#E2E8F0",
    },
    "typography": {
        "font_family": "Inter, system-ui, -apple-system, sans-serif",
        "scale": {"xs": "11px", "sm": "12px", "base": "14px", "lg": "18px", "xl": "22px"},
        "weights": {"regular": 400, "medium": 500, "semibold": 600, "bold": 700},
        "line_heights": {"tight": 1.25, "normal": 1.5, "relaxed": 1.65},
    },
    "spacing": {"xs": "4px", "sm": "8px", "md": "16px", "lg": "24px", "xl": "32px"},
    "radii": {"sm": "4px", "md": "8px", "lg": "12px"},
    "margins_mm": {"A4": 12, "A5": 10, "A3": 15, "Letter": 12, "Legal": 12, "Thermal 58mm": 2, "Thermal 80mm": 3},
}

LOCALE_PROFILES = {
    "en-IN": {
        "code": "en-IN",
        "label": "India (INR, DD-MM-YYYY)",
        "currency_code": "INR",
        "currency_symbol": "₹",
        "date_format": "%d-%m-%Y",
        "grouping": "indian",
        "direction": "ltr",
        "tax_label": "GST",
    },
    "en-US": {
        "code": "en-US",
        "label": "United States (USD, MM-DD-YYYY)",
        "currency_code": "USD",
        "currency_symbol": "$",
        "date_format": "%m-%d-%Y",
        "grouping": "western",
        "direction": "ltr",
        "tax_label": "Sales Tax",
    },
    "en-GB": {
        "code": "en-GB",
        "label": "United Kingdom (GBP, DD/MM/YYYY)",
        "currency_code": "GBP",
        "currency_symbol": "£",
        "date_format": "%d/%m/%Y",
        "grouping": "western",
        "direction": "ltr",
        "tax_label": "VAT",
    },
    "de-DE": {
        "code": "de-DE",
        "label": "Europe (EUR, DD.MM.YYYY)",
        "currency_code": "EUR",
        "currency_symbol": "€",
        "date_format": "%d.%m.%Y",
        "grouping": "western",
        "direction": "ltr",
        "tax_label": "VAT",
    },
    "ar-AE": {
        "code": "ar-AE",
        "label": "UAE (AED, RTL)",
        "currency_code": "AED",
        "currency_symbol": "AED ",
        "date_format": "%d/%m/%Y",
        "grouping": "western",
        "direction": "rtl",
        "tax_label": "VAT",
    },
}


def get_locale_profile(locale_code: str | None) -> dict:
    """Return a validated locale profile, defaulting to en-IN."""
    return LOCALE_PROFILES.get(locale_code or "en-IN", LOCALE_PROFILES["en-IN"])


def format_locale_date(value, locale_code: str = "en-IN") -> str:
    """Format a date/datetime for display without mutating underlying data."""
    if value is None:
        return ""
    profile = get_locale_profile(locale_code)
    if isinstance(value, (date, datetime)):
        return value.strftime(profile["date_format"])
    return str(value)


def format_locale_amount(amount, locale_code: str = "en-IN", decimals: int = 2) -> str:
    """Format a numeric amount for display only (no currency conversion)."""
    profile = get_locale_profile(locale_code)
    dec = Decimal(str(amount or 0))
    quant = f"{dec:,.{decimals}f}"
    if profile["grouping"] == "indian":
        whole, _, frac = quant.replace(",", "").partition(".")
        if len(whole) > 3:
            last3 = whole[-3:]
            rest = whole[:-3]
            parts = []
            while len(rest) > 2:
                parts.append(rest[-2:])
                rest = rest[:-2]
            if rest:
                parts.append(rest)
            whole = ",".join(reversed(parts)) + "," + last3
        quant = f"{whole}.{frac}" if frac else whole
    return f"{profile['currency_symbol']}{quant}"
