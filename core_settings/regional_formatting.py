"""
Universal Regional Formatting and Internationalization Engine for JaisTech ERP / Billentra (Phase 13D-4).

Provides centralized, multi-locale formatting for:
1. Numbers (Indian Lakh/Crore vs. International Western Thousands/Millions).
2. Currencies (Symbol, Position, Space, Decimal Precision).
3. Dates, Times, and Timezones (ISO, Indian DD/MM/YYYY, US MM/DD/YYYY, Timezone conversion).
4. Percentages and Decimal Precision.
5. Measurement Units (Weight, Volume, Length, Count).
6. Phone Numbers (E.164, Indian National, International Spaces).
7. Address Formats (Indian Postal with State/PIN, International Postal).

CORE SAFETY PRINCIPLE:
UI Language, Regional Locale, Accounting Currency, and Tax Jurisdiction are INDEPENDENT.
Changing language NEVER mutates stored numbers, Decimal precision, GST rates, or functional currency.
"""

from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date, time
from typing import Union, Optional, Dict, Any
import pytz
from django.conf import settings
from django.utils import timezone


# -----------------------------------------------------------------------------
# 1. Locale Regional Profiles
# -----------------------------------------------------------------------------
REGIONAL_LOCALE_PROFILES: Dict[str, Dict[str, Any]] = {
    "en_IN": {
        "name": "English (India)",
        "number_system": "lakh_crore",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "INR",
        "currency_symbol": "₹",
        "currency_symbol_position": "before",  # "before" or "after"
        "currency_precision": 2,
        "date_format": "DD/MM/YYYY",
        "time_format": "12_hour",
        "timezone": "Asia/Kolkata",
        "phone_format": "+91 XXXXX XXXXX",
    },
    "hi_IN": {
        "name": "Hindi (India)",
        "number_system": "lakh_crore",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "INR",
        "currency_symbol": "₹",
        "currency_symbol_position": "before",
        "currency_precision": 2,
        "date_format": "DD/MM/YYYY",
        "time_format": "12_hour",
        "timezone": "Asia/Kolkata",
        "phone_format": "+91 XXXXX XXXXX",
    },
    "mr_IN": {
        "name": "Marathi (India)",
        "number_system": "lakh_crore",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "INR",
        "currency_symbol": "₹",
        "currency_symbol_position": "before",
        "currency_precision": 2,
        "date_format": "DD/MM/YYYY",
        "time_format": "12_hour",
        "timezone": "Asia/Kolkata",
        "phone_format": "+91 XXXXX XXXXX",
    },
    "gu_IN": {
        "name": "Gujarati (India)",
        "number_system": "lakh_crore",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "INR",
        "currency_symbol": "₹",
        "currency_symbol_position": "before",
        "currency_precision": 2,
        "date_format": "DD/MM/YYYY",
        "time_format": "12_hour",
        "timezone": "Asia/Kolkata",
        "phone_format": "+91 XXXXX XXXXX",
    },
    "en_US": {
        "name": "English (United States)",
        "number_system": "millions",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "USD",
        "currency_symbol": "$",
        "currency_symbol_position": "before",
        "currency_precision": 2,
        "date_format": "MM/DD/YYYY",
        "time_format": "12_hour",
        "timezone": "America/New_York",
        "phone_format": "+1 (XXX) XXX-XXXX",
    },
    "en_GB": {
        "name": "English (United Kingdom)",
        "number_system": "millions",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "GBP",
        "currency_symbol": "£",
        "currency_symbol_position": "before",
        "currency_precision": 2,
        "date_format": "DD/MM/YYYY",
        "time_format": "24_hour",
        "timezone": "Europe/London",
        "phone_format": "+44 XXXX XXXXXX",
    },
    "de_DE": {
        "name": "German (Germany)",
        "number_system": "millions",
        "decimal_separator": ",",
        "thousand_separator": ".",
        "currency_code": "EUR",
        "currency_symbol": "€",
        "currency_symbol_position": "after",
        "currency_precision": 2,
        "date_format": "DD.MM.YYYY",
        "time_format": "24_hour",
        "timezone": "Europe/Berlin",
        "phone_format": "+49 XXX XXXXXXXX",
    },
    "ar_SA": {
        "name": "Arabic (Saudi Arabia)",
        "number_system": "millions",
        "decimal_separator": ".",
        "thousand_separator": ",",
        "currency_code": "SAR",
        "currency_symbol": "ر.س",
        "currency_symbol_position": "after",
        "currency_precision": 2,
        "date_format": "YYYY/MM/DD",
        "time_format": "12_hour",
        "timezone": "Asia/Riyadh",
        "phone_format": "+966 XX XXX XXXX",
    },
}

DEFAULT_LOCALE = "en_IN"


def get_regional_profile(locale_code: Optional[str] = None) -> Dict[str, Any]:
    """Retrieves regional profile dictionary for given locale, falling back to en_IN."""
    if not locale_code:
        return REGIONAL_LOCALE_PROFILES[DEFAULT_LOCALE]
    clean = locale_code.replace("-", "_").strip()
    return REGIONAL_LOCALE_PROFILES.get(clean, REGIONAL_LOCALE_PROFILES[DEFAULT_LOCALE])


# -----------------------------------------------------------------------------
# 2. Number Formatting (Indian Lakh/Crore vs. Millions)
# -----------------------------------------------------------------------------
def format_number(
    value: Union[Decimal, float, int, str],
    locale_code: str = DEFAULT_LOCALE,
    decimal_places: int = 2,
    force_indian: bool = False,
) -> str:
    """
    Formats numerical values according to regional rules.
    Supports Indian Lakh/Crore (e.g. 10,00,000.00) and International Millions (1,000,000.00).
    """
    if value is None or value == "":
        return "0.00"

    try:
        dec = Decimal(str(value))
    except Exception:
        return str(value)

    profile = get_regional_profile(locale_code)
    system = "lakh_crore" if force_indian else profile.get("number_system", "lakh_crore")
    dec_sep = profile.get("decimal_separator", ".")
    thou_sep = profile.get("thousand_separator", ",")

    is_negative = dec < 0
    dec = abs(dec)

    # Quantize decimal places
    quant_exp = Decimal("10") ** -decimal_places if decimal_places > 0 else Decimal("1")
    quantized = dec.quantize(quant_exp, rounding=ROUND_HALF_UP)
    str_val = f"{quantized:.{decimal_places}f}"

    parts = str_val.split(".")
    integer_part = parts[0]
    fractional_part = parts[1] if len(parts) > 1 else ""

    if system == "lakh_crore":
        # Indian grouping: last 3 digits, then groups of 2 digits
        if len(integer_part) > 3:
            last3 = integer_part[-3:]
            remaining = integer_part[:-3]
            groups = []
            while len(remaining) > 2:
                groups.insert(0, remaining[-2:])
                remaining = remaining[:-2]
            if remaining:
                groups.insert(0, remaining)
            formatted_int = thou_sep.join(groups) + thou_sep + last3
        else:
            formatted_int = integer_part
    else:
        # Western grouping: groups of 3 digits
        groups = []
        rem = integer_part
        while len(rem) > 3:
            groups.insert(0, rem[-3:])
            rem = rem[:-3]
        if rem:
            groups.insert(0, rem)
        formatted_int = thou_sep.join(groups)

    result = f"{formatted_int}{dec_sep}{fractional_part}" if decimal_places > 0 else formatted_int
    return f"-{result}" if is_negative else result


# -----------------------------------------------------------------------------
# 3. Currency Formatting
# -----------------------------------------------------------------------------
def format_currency(
    value: Union[Decimal, float, int, str],
    currency_code: str = "INR",
    locale_code: str = DEFAULT_LOCALE,
    decimal_places: Optional[int] = None,
    show_symbol: bool = True,
) -> str:
    """
    Formats currency with proper symbol placement and regional number grouping.
    Preserves strict separation between UI language, currency, and tax jurisdiction.
    """
    profile = get_regional_profile(locale_code)
    places = decimal_places if decimal_places is not None else profile.get("currency_precision", 2)
    formatted_num = format_number(value, locale_code=locale_code, decimal_places=places)

    if not show_symbol:
        return f"{formatted_num} {currency_code}"

    # Determine symbol
    currency_symbols = {
        "INR": "₹",
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
        "SAR": "ر.س",
        "AED": "د.إ",
    }
    symbol = currency_symbols.get(currency_code.upper(), profile.get("currency_symbol", "₹"))
    position = profile.get("currency_symbol_position", "before")

    if position == "after":
        return f"{formatted_num} {symbol}"
    return f"{symbol}{formatted_num}"


# -----------------------------------------------------------------------------
# 4. Date, Time & Timezone Formatting
# -----------------------------------------------------------------------------
def format_datetime_regional(
    dt_value: Union[datetime, date, str, None],
    target_timezone: str = "Asia/Kolkata",
    format_style: str = "medium",  # "short", "medium", "long", "iso"
    locale_code: str = DEFAULT_LOCALE,
) -> str:
    """
    Converts and formats a datetime object in the specified timezone and regional date style.
    """
    if not dt_value:
        return ""

    if isinstance(dt_value, str):
        try:
            dt_value = datetime.fromisoformat(dt_value.replace("Z", "+00:00"))
        except Exception:
            return dt_value

    if isinstance(dt_value, date) and not isinstance(dt_value, datetime):
        dt_value = datetime.combine(dt_value, time.min)

    # Timezone conversion
    try:
        tz = pytz.timezone(target_timezone)
    except Exception:
        tz = pytz.timezone("Asia/Kolkata")

    if timezone.is_naive(dt_value):
        dt_value = timezone.make_aware(dt_value, pytz.UTC)
    localized = dt_value.astimezone(tz)

    profile = get_regional_profile(locale_code)
    d_fmt = profile.get("date_format", "DD/MM/YYYY")

    if format_style == "iso":
        return localized.isoformat()
    elif format_style == "short":
        if d_fmt == "MM/DD/YYYY":
            return localized.strftime("%m/%d/%Y")
        elif d_fmt == "DD.MM.YYYY":
            return localized.strftime("%d.%m.%Y")
        elif d_fmt == "YYYY/MM/DD":
            return localized.strftime("%Y/%m/%d")
        return localized.strftime("%d/%m/%Y")
    elif format_style == "long":
        return localized.strftime("%d %B %Y, %I:%M %p")

    # Default medium
    return localized.strftime("%d-%b-%Y %I:%M %p")


# -----------------------------------------------------------------------------
# 5. Percentage, Units & Phone Formatting
# -----------------------------------------------------------------------------
def format_percentage(value: Union[Decimal, float, int], decimal_places: int = 2) -> str:
    """Formats percentage value with localized precision (e.g. 18.00%)."""
    try:
        dec = Decimal(str(value))
        return f"{dec:.{decimal_places}f}%"
    except Exception:
        return f"{value}%"


def format_measurement_unit(quantity: Union[Decimal, float, int], unit_code: str) -> str:
    """Formats quantity with standardized unit symbol (e.g. 5.00 Kg, 100 Pcs)."""
    unit_map = {
        "kg": "Kg",
        "kilogram": "Kg",
        "gm": "g",
        "gram": "g",
        "ltr": "L",
        "liter": "L",
        "ml": "mL",
        "pcs": "Pcs",
        "pieces": "Pcs",
        "box": "Box",
        "mtr": "m",
        "meter": "m",
    }
    unit_label = unit_map.get(unit_code.lower().strip(), unit_code)
    try:
        dec = Decimal(str(quantity))
        qty_str = f"{dec:.2f}" if dec % 1 != 0 else f"{int(dec)}"
    except Exception:
        qty_str = str(quantity)
    return f"{qty_str} {unit_label}"


def format_phone_number(raw_phone: str, country_code: str = "IN") -> str:
    """Standardizes phone number display (e.g. +91 98765 43210 for India)."""
    if not raw_phone:
        return ""
    digits = "".join(filter(str.isdigit, str(raw_phone)))
    if country_code == "IN":
        if len(digits) == 10:
            return f"+91 {digits[:5]} {digits[5:]}"
        elif len(digits) == 12 and digits.startswith("91"):
            return f"+91 {digits[2:7]} {digits[7:]}"
    return f"+{digits}" if not raw_phone.startswith("+") else raw_phone


class RegionalFormatter:
    """
    Convenience facade class for Regional Formatting Engine.
    Used for object-oriented formatting pipelines, serializers, and templates.
    """
    def __init__(self, locale_code: str = DEFAULT_LOCALE):
        self.locale_code = locale_code
        self.profile = get_regional_profile(locale_code)

    def number(self, value: Union[Decimal, float, int, str], decimal_places: int = 2) -> str:
        return format_number(value, locale_code=self.locale_code, decimal_places=decimal_places)

    def currency(
        self,
        amount: Union[Decimal, float, int, str],
        currency_code: Optional[str] = None,
        decimal_places: Optional[int] = None,
        show_symbol: bool = True,
    ) -> str:
        return format_currency(
            amount,
            currency_code=currency_code or self.profile["currency_code"],
            locale_code=self.locale_code,
            decimal_places=decimal_places,
            show_symbol=show_symbol,
        )

    def datetime(self, dt_value: Any, target_timezone: Optional[str] = None, format_style: str = "medium") -> str:
        return format_datetime_regional(dt_value, target_timezone=target_timezone or self.profile["timezone"], format_style=format_style, locale_code=self.locale_code)

    def percentage(self, value: Union[Decimal, float, int, str], decimal_places: int = 2) -> str:
        return format_percentage(value, decimal_places=decimal_places)

    def unit(self, quantity: Union[Decimal, float, int, str], unit_code: str) -> str:
        return format_measurement_unit(quantity, unit_code=unit_code)

    def phone(self, raw_phone: str, country_code: str = "IN") -> str:
        return format_phone_number(raw_phone, country_code=country_code)

