"""Weather cache.

Uses Django's cache framework so the weather API is not called on
every page refresh.  Cached data is keyed by ``(latitude, longitude)``
and expires after a configurable TTL.

If the API fails, the service falls back to cached data.  If no
cached data exists, the service reports that weather is unavailable.
"""

from __future__ import annotations

import logging
import datetime as dt_module
from datetime import datetime, timedelta
from typing import Optional

from django.core.cache import caches
from django.utils import timezone as django_timezone

from smart_dashboard.weather.providers._base import WeatherData

logger = logging.getLogger(__name__)

DEFAULT_CACHE_NAME = "default"
DEFAULT_TTL = 900  # 15 minutes
CACHE_KEY_PREFIX = "smart_dashboard:weather:"


def _get_cache():
    try:
        return caches[DEFAULT_CACHE_NAME]
    except Exception:  # pragma: no cover - defensive fallback
        from django.core.cache import locmem

        return locmem.LocMemCache("weather-fallback", default=DEFAULT_TTL)


def cache_key(latitude: float, longitude: float) -> str:
    """Build a stable cache key for a coordinate pair."""
    return f"{CACHE_KEY_PREFIX}{round(latitude, 4)}:{round(longitude, 4)}"


def _parse_last_updated(value):
    """Parse cached last_updated value back to a datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=dt_module.timezone.utc)
            return dt
        except ValueError:
            return None
    return None


def get_cached_weather(latitude: float, longitude: float) -> Optional[WeatherData]:
    """Return cached ``WeatherData`` for the given coordinates, or ``None``."""
    try:
        raw = _get_cache().get(cache_key(latitude, longitude))
    except Exception as exc:
        logger.warning("Weather cache read failed: %s", exc)
        return None
    if not raw:
        return None
    try:
        return WeatherData(
            temperature=raw["temperature"],
            feels_like=raw["feels_like"],
            condition=raw["condition"],
            icon=raw["icon"],
            humidity=raw["humidity"],
            wind_speed=raw["wind_speed"],
            location=raw["location"],
            last_updated=_parse_last_updated(raw["last_updated"]),
            provider=raw.get("provider", ""),
            extra=raw.get("extra", {}),
        )
    except (KeyError, TypeError) as exc:
        logger.warning("Weather cache entry malformed: %s", exc)
        return None


def set_cached_weather(latitude: float, longitude: float, data: WeatherData, *, ttl: int = DEFAULT_TTL) -> None:
    """Store ``WeatherData`` in the cache."""
    try:
        _get_cache().set(
            cache_key(latitude, longitude),
            data.to_dict(),
            timeout=ttl,
        )
    except Exception as exc:
        logger.warning("Weather cache write failed: %s", exc)


def is_cache_fresh(latitude: float, longitude: float, *, max_age: timedelta = timedelta(minutes=15)) -> bool:
    """Return ``True`` when cached data exists and is younger than ``max_age``."""
    data = get_cached_weather(latitude, longitude)
    if data is None or data.last_updated is None:
        return False
    return (django_timezone.now() - data.last_updated) <= max_age


def invalidate(latitude: float, longitude: float) -> None:
    """Drop cached weather for the given coordinates."""
    try:
        _get_cache().delete(cache_key(latitude, longitude))
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Weather cache invalidation failed: %s", exc)


def clear_all() -> None:
    """Drop all cached weather entries."""
    cache_inst = _get_cache()
    try:
        cache_inst.delete_pattern(f"{CACHE_KEY_PREFIX}*")
    except Exception:
        try:
            for key in list(cache_inst._cache.keys()):
                if CACHE_KEY_PREFIX in key:
                    cache_inst._cache.pop(key, None)
        except Exception:
            try:
                cache_inst.clear()
            except Exception as exc:
                logger.warning("Weather cache clear failed: %s", exc)
