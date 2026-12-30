from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta

from django.test import TestCase, override_settings
from django.core.cache import cache

from smart_dashboard.weather.providers._base import (
    WeatherProvider,
    WeatherData,
    WeatherUnavailableError,
    icon_for_condition,
)
from smart_dashboard.weather.providers.openmeteo import OpenMeteoProvider
from smart_dashboard.weather.service import WeatherService
from smart_dashboard.weather.cache import (
    get_cached_weather,
    set_cached_weather,
    is_cache_fresh,
    invalidate,
    clear_all,
)


class TestIconForCondition(TestCase):
    def test_clear_returns_sun_icon(self):
        self.assertEqual(icon_for_condition("clear"), "bi bi-sun")

    def test_rain_returns_cloud_rain_icon(self):
        self.assertEqual(icon_for_condition("rain"), "bi bi-cloud-rain")

    def test_unknown_returns_cloud_icon(self):
        self.assertEqual(icon_for_condition("unknown"), "bi bi-cloud")

    def test_empty_returns_cloud_icon(self):
        self.assertEqual(icon_for_condition(""), "bi bi-cloud")

    def test_case_insensitive(self):
        self.assertEqual(icon_for_condition("CLEAR"), "bi bi-sun")
        self.assertEqual(icon_for_condition("Rain"), "bi bi-cloud-rain")


class TestWeatherData(TestCase):
    def test_to_dict_returns_all_fields(self):
        now = datetime.now(timezone.utc)
        data = WeatherData(
            temperature=28.5,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=65,
            wind_speed=12.5,
            location="Kanpur",
            last_updated=now,
            provider="openmeteo",
            extra={"weather_code": 0},
        )
        d = data.to_dict()
        self.assertEqual(d["temperature"], 28.5)
        self.assertEqual(d["feels_like"], 30.0)
        self.assertEqual(d["condition"], "Clear")
        self.assertEqual(d["icon"], "bi bi-sun")
        self.assertEqual(d["humidity"], 65)
        self.assertEqual(d["wind_speed"], 12.5)
        self.assertEqual(d["location"], "Kanpur")
        self.assertEqual(d["provider"], "openmeteo")
        self.assertEqual(d["extra"], {"weather_code": 0})
        self.assertIsNotNone(d["last_updated"])

    def test_default_fields(self):
        now = datetime.now(timezone.utc)
        data = WeatherData(
            temperature=20.0,
            feels_like=22.0,
            condition="Cloudy",
            icon="bi bi-clouds",
            humidity=70,
            wind_speed=5.0,
            location="Delhi",
            last_updated=now,
        )
        self.assertEqual(data.provider, "")
        self.assertEqual(data.extra, {})


class TestOpenMeteoProvider(TestCase):
    def test_fetch_weather_with_mocked_api(self):
        provider = OpenMeteoProvider()
        mock_payload = {
            "current": {
                "temperature_2m": 28.5,
                "relative_humidity_2m": 65,
                "apparent_temperature": 30.0,
                "weather_code": 0,
                "wind_speed_10m": 12.5,
                "time": "2026-09-23T11:00:00Z",
            }
        }
        with patch.object(provider, "_parse", return_value=WeatherData(
            temperature=28.5,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=65,
            wind_speed=12.5,
            location="",
            last_updated=datetime.now(timezone.utc),
            provider="openmeteo",
        )):
            result = provider.fetch_weather(
                latitude=26.4499, longitude=80.3319, location="Kanpur"
            )
        self.assertIsInstance(result, WeatherData)
        self.assertEqual(result.temperature, 28.5)
        self.assertEqual(result.condition, "Clear")

    def test_fetch_weather_raises_on_api_failure(self):
        provider = OpenMeteoProvider(api_url="https://invalid.example.com/api")
        with self.assertRaises(WeatherUnavailableError):
            provider.fetch_weather(latitude=26.4499, longitude=80.3319)

    def test_fetch_by_location_raises(self):
        provider = OpenMeteoProvider()
        with self.assertRaises(WeatherUnavailableError):
            provider.fetch_by_location("Kanpur")

    def test_parse_weather_code_mapping(self):
        provider = OpenMeteoProvider()
        now = datetime.now(timezone.utc)

        test_cases = [
            (0, "Clear", "bi bi-sun"),
            (1, "Mostly clear", "bi bi-cloud-sun"),
            (2, "Partly cloudy", "bi bi-cloud-sun"),
            (3, "Overcast", "bi bi-clouds"),
            (45, "Fog", "bi bi-cloud-fog"),
            (61, "Light rain", "bi bi-cloud-rain"),
            (63, "Rain", "bi bi-cloud-rain"),
            (71, "Light snow", "bi bi-snow"),
            (95, "Thunderstorm", "bi bi-cloud-lightning"),
        ]
        for code, expected_condition, expected_icon in test_cases:
            with self.subTest(code=code):
                result = provider._map_weather_code(code)
                self.assertEqual(result[0], expected_condition)
                self.assertEqual(result[1], expected_icon)

    def test_parse_malformed_payload_returns_none(self):
        provider = OpenMeteoProvider()
        result = provider._parse({}, location="Kanpur")
        self.assertIsNone(result)

    def test_parse_missing_fields_raises(self):
        provider = OpenMeteoProvider()
        payload = {"current": {"temperature_2m": "not_a_number"}}
        with self.assertRaises(WeatherUnavailableError):
            provider._parse(payload, location="Kanpur")


class TestWeatherService(TestCase):
    def setUp(self):
        clear_all()

    def tearDown(self):
        clear_all()

    def test_get_weather_returns_data(self):
        service = WeatherService(provider=MagicMock())
        mock_data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        service.provider.fetch_weather.return_value = mock_data

        result = service.get_weather(
            latitude=26.4499, longitude=80.3319, location="Kanpur"
        )
        self.assertEqual(result.temperature, 28.0)
        self.assertEqual(result.location, "Kanpur")

    def test_get_weather_uses_cache_when_fresh(self):
        service = WeatherService(provider=MagicMock())
        cached = WeatherData(
            temperature=25.0,
            feels_like=27.0,
            condition="Cloudy",
            icon="bi bi-clouds",
            humidity=80,
            wind_speed=5.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        set_cached_weather(26.4499, 80.3319, cached, ttl=900)

        result = service.get_weather(
            latitude=26.4499, longitude=80.3319, location="Kanpur"
        )
        self.assertEqual(result.temperature, 25.0)
        service.provider.fetch_weather.assert_not_called()

    def test_get_weather_falls_back_to_stale_cache(self):
        service = WeatherService(provider=MagicMock())
        stale = WeatherData(
            temperature=22.0,
            feels_like=24.0,
            condition="Rain",
            icon="bi bi-cloud-rain",
            humidity=90,
            wind_speed=20.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        set_cached_weather(26.4499, 80.3319, stale, ttl=900)

        service.provider.fetch_weather.side_effect = WeatherUnavailableError("API down")

        result = service.get_weather(
            latitude=26.4499, longitude=80.3319, location="Kanpur"
        )
        self.assertEqual(result.temperature, 22.0)

    def test_get_weather_raises_when_no_cache(self):
        service = WeatherService(provider=MagicMock())
        service.provider.fetch_weather.side_effect = WeatherUnavailableError("API down")

        with self.assertRaises(WeatherUnavailableError):
            service.get_weather(latitude=26.4499, longitude=80.3319)

    def test_get_weather_safe_returns_none_on_failure(self):
        service = WeatherService(provider=MagicMock())
        service.provider.fetch_weather.side_effect = WeatherUnavailableError("API down")

        result = service.get_weather_safe(
            latitude=26.4499, longitude=80.3319
        )
        self.assertIsNone(result)

    def test_get_weather_force_refresh_bypasses_cache(self):
        service = WeatherService(provider=MagicMock())
        cached = WeatherData(
            temperature=20.0,
            feels_like=22.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=50,
            wind_speed=5.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        set_cached_weather(26.4499, 80.3319, cached, ttl=900)

        fresh = WeatherData(
            temperature=30.0,
            feels_like=33.0,
            condition="Sunny",
            icon="bi bi-sun",
            humidity=40,
            wind_speed=8.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        service.provider.fetch_weather.return_value = fresh

        result = service.get_weather(
            latitude=26.4499, longitude=80.3319, force_refresh=True
        )
        self.assertEqual(result.temperature, 30.0)

    def test_invalidate_clears_cache(self):
        service = WeatherService(provider=MagicMock())
        cached = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        set_cached_weather(26.4499, 80.3319, cached, ttl=900)

        service.invalidate(26.4499, 80.3319)
        result = get_cached_weather(26.4499, 80.3319)
        self.assertIsNone(result)


class TestWeatherCache(TestCase):
    def setUp(self):
        clear_all()

    def tearDown(self):
        clear_all()

    def test_set_and_get_cached_weather(self):
        data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        set_cached_weather(26.4499, 80.3319, data, ttl=900)
        result = get_cached_weather(26.4499, 80.3319)
        self.assertIsNotNone(result)
        self.assertEqual(result.temperature, 28.0)
        self.assertEqual(result.location, "Kanpur")

    def test_get_cached_weather_returns_none_when_missing(self):
        result = get_cached_weather(0.0, 0.0)
        self.assertIsNone(result)

    def test_is_cache_fresh_returns_true_for_recent(self):
        data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        set_cached_weather(26.4499, 80.3319, data, ttl=900)
        self.assertTrue(is_cache_fresh(26.4499, 80.3319))

    def test_is_cache_fresh_returns_false_for_old(self):
        data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        set_cached_weather(26.4499, 80.3319, data, ttl=900)
        self.assertFalse(is_cache_fresh(26.4499, 80.3319, max_age=timedelta(minutes=15)))

    def test_is_cache_fresh_returns_false_when_no_cache(self):
        self.assertFalse(is_cache_fresh(26.4499, 80.3319))

    def test_invalidate_removes_entry(self):
        data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        set_cached_weather(26.4499, 80.3319, data, ttl=900)
        invalidate(26.4499, 80.3319)
        self.assertIsNone(get_cached_weather(26.4499, 80.3319))

    def test_clear_all_removes_all(self):
        data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        set_cached_weather(26.4499, 80.3319, data, ttl=900)
        set_cached_weather(27.0, 81.0, data, ttl=900)
        clear_all()
        self.assertIsNone(get_cached_weather(26.4499, 80.3319))
        self.assertIsNone(get_cached_weather(27.0, 81.0))

    def test_cache_key_is_stable(self):
        from smart_dashboard.weather.cache import cache_key
        key1 = cache_key(26.4499, 80.3319)
        key2 = cache_key(26.4499, 80.3319)
        self.assertEqual(key1, key2)
        self.assertTrue(key1.startswith("smart_dashboard:weather:"))


class TestWeatherServiceIntegration(TestCase):
    def setUp(self):
        clear_all()

    def tearDown(self):
        clear_all()

    @patch("smart_dashboard.weather.service.OpenMeteoProvider")
    def test_dashboard_weather_flow(self, mock_provider_cls):
        mock_provider = MagicMock()
        mock_provider_cls.return_value = mock_provider
        mock_data = WeatherData(
            temperature=28.5,
            feels_like=30.2,
            condition="Clear",
            icon="bi bi-sun",
            humidity=65,
            wind_speed=12.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
            provider="openmeteo",
        )
        mock_provider.fetch_weather.return_value = mock_data

        from smart_dashboard.weather.service import WeatherService
        service = WeatherService(provider=mock_provider)
        result = service.get_weather(
            latitude=26.4499, longitude=80.3319, location="Kanpur"
        )

        self.assertEqual(result.temperature, 28.5)
        self.assertEqual(result.condition, "Clear")
        self.assertEqual(result.provider, "openmeteo")
        mock_provider.fetch_weather.assert_called_once()

    @patch("smart_dashboard.weather.service.OpenMeteoProvider")
    def test_dashboard_weather_caching_prevents_repeated_calls(self, mock_provider_cls):
        mock_provider = MagicMock()
        mock_provider_cls.return_value = mock_provider
        mock_data = WeatherData(
            temperature=28.0,
            feels_like=30.0,
            condition="Clear",
            icon="bi bi-sun",
            humidity=60,
            wind_speed=10.0,
            location="Kanpur",
            last_updated=datetime.now(timezone.utc),
        )
        mock_provider.fetch_weather.return_value = mock_data

        from smart_dashboard.weather.service import WeatherService
        service = WeatherService(provider=mock_provider)

        service.get_weather(latitude=26.4499, longitude=80.3319)
        service.get_weather(latitude=26.4499, longitude=80.3319)

        mock_provider.fetch_weather.assert_called_once()
