"""Template tags for the weather widget."""

from django import template

from smart_dashboard.weather.providers._base import WeatherData

register = template.Library()


@register.simple_tag
def weather_icon_class(weather):
    """Return the Bootstrap icon class for the given weather payload."""
    if not weather:
        return "bi bi-cloud"
    icon = weather.get("icon") if isinstance(weather, dict) else getattr(weather, "icon", None)
    return icon or "bi bi-cloud"


@register.simple_tag
def weather_temperature_celsius(weather):
    """Return the temperature rounded to an integer for display."""
    if not weather:
        return "--"
    temp = weather.get("temperature") if isinstance(weather, dict) else getattr(weather, "temperature", None)
    if temp is None:
        return "--"
    return str(int(round(temp)))


@register.inclusion_tag("smart_dashboard/weather_card.html", takes_context=True)
def weather_card(context):
    """Render the weather card using the dashboard weather payload."""
    request = context.get("request")
    smart_dashboard_data = context.get("smart_dashboard_data") or {}
    weather = smart_dashboard_data.get("weather") if isinstance(smart_dashboard_data, dict) else None
    return {
        "request": request,
        "weather": weather,
    }


@register.simple_tag
def weather_is_available(weather):
    """Return ``True`` when the weather payload contains usable data."""
    if not weather:
        return False
    if isinstance(weather, dict):
        return bool(weather.get("available") and weather.get("weather"))
    return isinstance(weather, WeatherData)