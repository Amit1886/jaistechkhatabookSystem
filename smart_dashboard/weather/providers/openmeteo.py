"""Open-Meteo weather provider.

Open-Meteo is a free, open-source weather API that requires no API key.
See https://open-meteo.com/ for usage terms and licensing.

Provider code is fully isolated: the service layer only ever calls
``fetch_weather`` on the provider interface, so switching to another
provider (e.g. OpenWeatherMap, WeatherAPI) requires only a new
``WeatherProvider`` subclass.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from smart_dashboard.weather.providers._base import (
    WeatherData,
    WeatherProvider,
    WeatherUnavailableError,
    icon_for_condition,
)

logger = logging.getLogger(__name__)

OPEN_METEO_API_URL = "https://api.open-meteo.com/v1/forecast"


class OpenMeteoProvider(WeatherProvider):
    """Weather provider backed by the Open-Meteo API."""

    name = "openmeteo"

    def __init__(self, *, api_url: str = OPEN_METEO_API_URL, timeout: float = 10.0) -> None:
        self.api_url = api_url
        self.timeout = timeout

    def fetch_weather(
        self,
        *,
        latitude: float,
        longitude: float,
        location: str = "",
    ) -> WeatherData:
        """Fetch current weather for the given coordinates.

        Raises ``WeatherUnavailableError`` when the API is unreachable
        or returns malformed data — never returns fake weather.
        """
        try:
            import requests
        except ImportError as exc:  # pragma: no cover - requests is a hard dependency
            raise WeatherUnavailableError("requests library is not available") from exc

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            "timezone": "auto",
            "wind_speed_unit": "kmh",
        }

        try:
            response = requests.get(self.api_url, params=params, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            logger.warning("Open-Meteo request failed: %s", exc)
            raise WeatherUnavailableError(f"Open-Meteo request failed: {exc}") from exc

        data = self._parse(payload, location=location)
        if data is None:
            raise WeatherUnavailableError("Open-Meteo returned no current weather data")
        return data

    def fetch_by_location(self, location: str) -> WeatherData:
        """Open-Meteo does not perform geocoding; coordinates are required."""
        raise WeatherUnavailableError(
            "OpenMeteoProvider requires coordinates; use fetch_weather() instead"
        )

    def _parse(self, payload: dict[str, Any], *, location: str) -> WeatherData | None:
        current = payload.get("current") if isinstance(payload, dict) else None
        if not isinstance(current, dict):
            return None

        try:
            temperature = float(current["temperature_2m"])
            feels_like = float(current["apparent_temperature"])
            humidity = int(current["relative_humidity_2m"])
            wind_speed = float(current["wind_speed_10m"])
            weather_code = int(current.get("weather_code", 0))
            time_str = current.get("time")
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Open-Meteo returned malformed current data: %s", exc)
            raise WeatherUnavailableError("Open-Meteo returned malformed current data") from exc

        last_updated = self._parse_time(time_str)
        condition, icon = self._map_weather_code(weather_code)

        return WeatherData(
            temperature=temperature,
            feels_like=feels_like,
            condition=condition,
            icon=icon,
            humidity=humidity,
            wind_speed=wind_speed,
            location=location,
            last_updated=last_updated,
            provider=self.name,
            extra={"weather_code": weather_code, "raw": current},
        )

    @staticmethod
    def _parse_time(time_str: Any) -> datetime:
        if not time_str:
            return datetime.now(timezone.utc)
        if isinstance(time_str, datetime):
            return time_str
        try:
            return datetime.fromisoformat(str(time_str))
        except ValueError:
            return datetime.now(timezone.utc)

    @staticmethod
    def _map_weather_code(code: int) -> tuple[str, str]:
        """Map a WMO weather code to a human-readable condition + icon.

        Reference: https://open-meteo.com/en/docs#weathervariables
        """
        mapping = {
            0: ("Clear", "bi bi-sun"),
            1: ("Mostly clear", "bi bi-cloud-sun"),
            2: ("Partly cloudy", "bi bi-cloud-sun"),
            3: ("Overcast", "bi bi-clouds"),
            45: ("Fog", "bi bi-cloud-fog"),
            48: ("Rime fog", "bi bi-cloud-fog"),
            51: ("Light drizzle", "bi bi-cloud-drizzle"),
            53: ("Drizzle", "bi bi-cloud-drizzle"),
            55: ("Heavy drizzle", "bi bi-cloud-drizzle"),
            56: ("Freezing drizzle", "bi bi-cloud-drizzle"),
            57: ("Freezing drizzle", "bi bi-cloud-drizzle"),
            61: ("Light rain", "bi bi-cloud-rain"),
            63: ("Rain", "bi bi-cloud-rain"),
            65: ("Heavy rain", "bi bi-cloud-rain"),
            66: ("Freezing rain", "bi bi-cloud-rain"),
            67: ("Freezing rain", "bi bi-cloud-rain"),
            71: ("Light snow", "bi bi-snow"),
            73: ("Snow", "bi bi-snow"),
            75: ("Heavy snow", "bi bi-snow"),
            77: ("Snow grains", "bi bi-snow"),
            80: ("Light rain showers", "bi bi-cloud-rain"),
            81: ("Rain showers", "bi bi-cloud-rain"),
            82: ("Violent rain showers", "bi bi-cloud-rain"),
            85: ("Snow showers", "bi bi-snow"),
            86: ("Heavy snow showers", "bi bi-snow"),
            95: ("Thunderstorm", "bi bi-cloud-lightning"),
            96: ("Thunderstorm with hail", "bi bi-cloud-lightning"),
            99: ("Thunderstorm with heavy hail", "bi bi-cloud-lightning"),
        }
        return mapping.get(code, ("Unknown", icon_for_condition("cloudy")))