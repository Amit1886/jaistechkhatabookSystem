"""
Regional Formatting and Internationalization Template Filters.
Provides template filters for formatting:
- Numbers (Indian lakh/crore vs. Millions)
- Currency (₹ / $ / € etc.)
- Dates / Times with Timezone conversion
- Percentages
- Measurement Units
- Phone numbers
"""

from django import template
from core_settings.regional_formatting import (
    format_number,
    format_currency,
    format_datetime_regional,
    format_percentage,
    format_measurement_unit,
    format_phone_number,
)

register = template.Library()


@register.filter(name="format_number")
def filter_format_number(value, locale_code="en_IN"):
    """Usage: {{ amount|format_number:"hi_IN" }}"""
    return format_number(value, locale_code=locale_code)


@register.filter(name="format_currency")
def filter_format_currency(value, currency_and_locale=None):
    """
    Usage:
    {{ amount|format_currency }} -> defaults to INR / en_IN
    {{ amount|format_currency:"USD,en_US" }}
    {{ amount|format_currency:"SAR,ar_SA" }}
    """
    currency_code = "INR"
    locale_code = "en_IN"
    if currency_and_locale:
        parts = [p.strip() for p in str(currency_and_locale).split(",")]
        if len(parts) >= 1 and parts[0]:
            currency_code = parts[0]
        if len(parts) >= 2 and parts[1]:
            locale_code = parts[1]
    return format_currency(value, currency_code=currency_code, locale_code=locale_code)


@register.filter(name="format_datetime_regional")
def filter_format_datetime_regional(value, tz_and_style=None):
    """
    Usage:
    {{ dt|format_datetime_regional }}
    {{ dt|format_datetime_regional:"Asia/Kolkata,medium" }}
    """
    tz_name = "Asia/Kolkata"
    style = "medium"
    if tz_and_style:
        parts = [p.strip() for p in str(tz_and_style).split(",")]
        if len(parts) >= 1 and parts[0]:
            tz_name = parts[0]
        if len(parts) >= 2 and parts[1]:
            style = parts[1]
    return format_datetime_regional(value, target_timezone=tz_name, format_style=style)


@register.filter(name="format_percentage")
def filter_format_percentage(value, precision=2):
    """Usage: {{ rate|format_percentage:2 }}"""
    try:
        p = int(precision)
    except Exception:
        p = 2
    return format_percentage(value, decimal_places=p)


@register.filter(name="format_unit")
def filter_format_unit(value, unit_code="Kg"):
    """Usage: {{ qty|format_unit:"Kg" }}"""
    return format_measurement_unit(value, unit_code=unit_code)


@register.filter(name="format_phone")
def filter_format_phone(value, country="IN"):
    """Usage: {{ phone|format_phone:"IN" }}"""
    return format_phone_number(value, country_code=country)
