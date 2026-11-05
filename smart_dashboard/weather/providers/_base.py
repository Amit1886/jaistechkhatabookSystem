"""Base weather provider contract.

Every provider must implement ``fetch_weather`` and return a
``WeatherData`` instance.  The service layer never calls a provider
directly — it always goes through ``WeatherProvider`` so the underlying
API can be swapped out without touching the service or dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


class WeatherUnavailableError(Exception):
    """Raised when a provider cannot return usable weather data."""


@dataclass
class WeatherData:
    """Normalised weather payload returned by every provider."""

    temperature: float
    feels_like: float
    condition: str
    icon: str
    humidity: int
    wind_speed: float
    location: str
    last_updated: datetime
    provider: str = ""
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "temperature": self.temperature,
            "feels_like": self.feels_like,
            "condition": self.condition,
            "icon": self.icon,
            "humidity": self.humidity,
            "wind_speed": self.wind_speed,
            "location": self.location,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
            "provider": self.provider,
            "extra": self.extra,
        }


class WeatherProvider:
    """Abstract base class for weather providers."""

    name: str = "base"

    def fetch_weather(self, *, latitude: float, longitude: float, location: str = "") -> WeatherData:  # pragma: no cover - abstract
        raise NotImplementedError("Subclasses must implement fetch_weather")

    def fetch_by_location(self, location: str) -> WeatherData:  # pragma: no cover - abstract
        """Resolve a location name to coordinates and fetch weather.

        Default implementation raises ``WeatherUnavailableError`` because
        most providers require explicit coordinates.
        """
        raise WeatherUnavailableError(
            f"{self.__class__.__name__} does not support location-name resolution"
        )


def icon_for_condition(condition: str) -> str:
    """Map a weather condition string to a Bootstrap icon class.

    Used by providers to normalise their own condition strings into a
    common icon vocabulary understood by the dashboard templates.
    """
    c = (condition or "").strip().lower()
    mapping = {
        "clear": "bi bi-sun",
        "sunny": "bi bi-sun",
        "mostly clear": "bi bi-cloud-sun",
        "partly cloudy": "bi bi-cloud-sun",
        "cloudy": "bi bi-clouds",
        "overcast": "bi bi-clouds",
        "fog": "bi bi-cloud-fog",
        "mist": "bi bi-cloud-fog",
        "drizzle": "bi bi-cloud-drizzle",
        "rain": "bi bi-cloud-rain",
        "heavy rain": "bi bi-cloud-rain",
        "snow": "bi bi-snow",
        "heavy snow": "bi bi-snow",
        "thunderstorm": "bi bi-cloud-lightning",
        "thunderstorm with rain": "bi bi-cloud-lightning-rain",
    }
    return mapping.get(c, "bi bi-cloud")