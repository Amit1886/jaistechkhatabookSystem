"""Weather service.

Orchestrates the provider + cache layer:

1. Check the cache for fresh data.
2. If fresh, return it.
3. Otherwise, call the provider.
4. On success, cache the result and return it.
5. On failure, fall back to stale cached data if available.
6. If nothing is available, raise ``WeatherUnavailableError``.

The service never calls the weather API directly — it always goes
through a ``WeatherProvider`` implementation, so the underlying API
can be swapped without touching the dashboard.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Optional

from smart_dashboard.weather.cache import (
    get_cached_weather,
    is_cache_fresh,
    set_cached_weather,
)
from smart_dashboard.weather.providers._base import (
    WeatherData,
    WeatherProvider,
    WeatherUnavailableError,
)
from smart_dashboard.weather.providers.openmeteo import OpenMeteoProvider

logger = logging.getLogger(__name__)

DEFAULT_CACHE_TTL = 900  # 15 minutes
DEFAULT_MAX_AGE = timedelta(hours=2)  # accept stale cache up to 2 hours old


class WeatherService:
    """High-level weather service used by the dashboard."""

    def __init__(
        self,
        provider: Optional[WeatherProvider] = None,
        *,
        cache_ttl: int = DEFAULT_CACHE_TTL,
        max_cache_age: timedelta = DEFAULT_MAX_AGE,
    ) -> None:
        self.provider = provider or OpenMeteoProvider()
        self.cache_ttl = cache_ttl
        self.max_cache_age = max_cache_age

    def get_weather(
        self,
        *,
        latitude: float,
        longitude: float,
        location: str = "",
        force_refresh: bool = False,
    ) -> WeatherData:
        """Return weather for the given coordinates.

        Raises ``WeatherUnavailableError`` when no data can be obtained
        from the provider or the cache.
        """
        if not force_refresh and is_cache_fresh(latitude, longitude):
            cached = get_cached_weather(latitude, longitude)
            if cached is not None:
                return cached

        try:
            data = self.provider.fetch_weather(
                latitude=latitude,
                longitude=longitude,
                location=location,
            )
            set_cached_weather(latitude, longitude, data, ttl=self.cache_ttl)
            return data
        except WeatherUnavailableError:
            stale = get_cached_weather(latitude, longitude)
            if stale is not None:
                logger.info(
                    "Provider failed; returning stale cached weather for %s",
                    location or f"({latitude},{longitude})",
                )
                return stale
            raise

    def get_weather_safe(
        self,
        *,
        latitude: float,
        longitude: float,
        location: str = "",
        force_refresh: bool = False,
    ) -> Optional[WeatherData]:
        """Like ``get_weather`` but returns ``None`` instead of raising."""
        try:
            return self.get_weather(
                latitude=latitude,
                longitude=longitude,
                location=location,
                force_refresh=force_refresh,
            )
        except WeatherUnavailableError as exc:
            logger.warning("Weather unavailable: %s", exc)
            return None

    def invalidate(self, latitude: float, longitude: float) -> None:
        """Drop cached weather for the given coordinates."""
        from smart_dashboard.weather.cache import invalidate

        invalidate(latitude, longitude)


def get_default_service() -> WeatherService:
    """Return a singleton ``WeatherService`` with the default provider."""
    return _default_service


_default_service = WeatherService()