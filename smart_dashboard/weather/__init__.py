"""Weather provider abstraction.

Architecture:
    Dashboard
    ↓
    WeatherService
    ↓
    WeatherProvider
    ↓
    Weather API (Open-Meteo, etc.)
    ↓
    Cache

Provider-specific code is isolated so the provider can be changed later
without touching the service or the dashboard.
"""

from smart_dashboard.weather.providers._base import (
    WeatherProvider,
    WeatherData,
    WeatherUnavailableError,
)
from smart_dashboard.weather.providers.openmeteo import OpenMeteoProvider
from smart_dashboard.weather.service import WeatherService

__all__ = [
    "WeatherProvider",
    "WeatherData",
    "WeatherUnavailableError",
    "OpenMeteoProvider",
    "WeatherService",
]