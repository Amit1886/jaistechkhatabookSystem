"""Tests for the internal calendar system (models, views, services)."""
import json
from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from smart_dashboard.models import Holiday, CalendarEvent, Festival


User = get_user_model()
from khataapp.models import UserProfile


class HolidayModelTests(TestCase):
    def test_holiday_creation_national(self):
        h = Holiday.objects.create(
            name="Republic Day",
            date=date(2026, 1, 26),
            holiday_type="national",
            is_active=True,
            description="National holiday",
        )
        self.assertEqual(h.holiday_type, "national")
        self.assertTrue(h.is_active)
        self.assertEqual(str(h), "Republic Day - 2026-01-26")

    def test_holiday_creation_state(self):
        h = Holiday.objects.create(
            name="State Formation Day",
            date=date(2026, 3, 6),
            holiday_type="state",
            is_active=True,
        )
        self.assertEqual(h.holiday_type, "state")

    def test_holiday_creation_company(self):
        h = Holiday.objects.create(
            name="Company Founders Day",
            date=date(2026, 5, 15),
            holiday_type="company",
            is_active=False,
        )
        self.assertEqual(h.holiday_type, "company")
        self.assertFalse(h.is_active)

    def test_holiday_creation_branch(self):
        h = Holiday.objects.create(
            name="Branch Anniversary",
            date=date(2026, 6, 10),
            holiday_type="branch",
            is_active=True,
        )
        self.assertEqual(h.holiday_type, "branch")

    def test_holiday_type_badge_class(self):
        h = Holiday(holiday_type="national")
        self.assertIn("good", h.get_type_badge_class())
        h = Holiday(holiday_type="state")
        self.assertIn("watch", h.get_type_badge_class())
        h = Holiday(holiday_type="company")
        self.assertIn("warn", h.get_type_badge_class())
        h = Holiday(holiday_type="branch")
        self.assertIn("risk", h.get_type_badge_class())

    def test_holiday_default_is_active(self):
        h = Holiday.objects.create(name="Test", date=date(2026, 1, 1), holiday_type="national")
        self.assertTrue(h.is_active)


class FestivalModelTests(TestCase):
    def test_festival_creation(self):
        f = Festival.objects.create(
            name="Diwali",
            date=date(2026, 11, 15),
            festival_type="religious",
            description="Festival of lights",
            icon_category="diwali",
            is_active=True,
        )
        self.assertEqual(f.name, "Diwali")
        self.assertEqual(f.festival_type, "religious")
        self.assertTrue(f.is_active)
        self.assertEqual(str(f), "Diwali - 2026-11-15")

    def test_festival_inactive(self):
        f = Festival.objects.create(
            name="Holi",
            date=date(2026, 3, 1),
            festival_type="cultural",
            icon_category="holi",
            is_active=False,
        )
        self.assertFalse(f.is_active)

    def test_festival_get_icon_class(self):
        f = Festival(icon_category="diwali")
        self.assertEqual(f.get_icon_class(), "bi bi-stars")

        f = Festival(icon_category="holi")
        self.assertEqual(f.get_icon_class(), "bi bi-brush")

        f = Festival(icon_category="christmas")
        self.assertEqual(f.get_icon_class(), "bi bi-tree")

        f = Festival(icon_category="default")
        self.assertEqual(f.get_icon_class(), "bi bi-star")

    def test_festival_type_badge_class(self):
        test_cases = {
            "religious": "good",
            "national": "watch",
            "cultural": "warn",
            "seasonal": "info",
            "regional": "risk",
        }
        for ftype, badge in test_cases.items():
            f = Festival(festival_type=ftype)
            self.assertIn(badge, f.get_type_badge_class())

    def test_festival_default_active(self):
        f = Festival.objects.create(name="Test Festival", date=date(2026, 1, 1), festival_type="cultural")
        self.assertTrue(f.is_active)


class CalendarEventModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="test@example.com", username="testuser", password="pass12345")
        UserProfile.objects.get_or_create(user=self.user, defaults={"full_name": "Test User"})

    def test_event_creation(self):
        now = timezone.now()
        end = now + timedelta(hours=1)
        ev = CalendarEvent.objects.create(
            user=self.user,
            title="Meeting",
            description="Team meeting",
            start_datetime=now,
            end_datetime=end,
            is_all_day=False,
            is_reminder=True,
            reminder_minutes=15,
            color="#ff0000",
        )
        self.assertEqual(ev.title, "Meeting")
        self.assertTrue(ev.is_reminder)
        self.assertEqual(ev.reminder_minutes, 15)

    def test_event_default_color(self):
        ev = CalendarEvent(
            user=self.user,
            title="Test",
            start_datetime=timezone.now(),
            end_datetime=timezone.now() + timedelta(hours=1),
        )
        self.assertEqual(ev.color, "#0f766e")


class CalendarViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="test@example.com", username="testuser", password="pass12345")
        UserProfile.objects.get_or_create(user=self.user, defaults={"full_name": "Test User"})

    def test_calendar_view_requires_login(self):
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 302)

    def test_calendar_view_with_login(self):
        self.client.force_login(self.user)
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "smart_dashboard/calendar_view.html")

    def test_calendar_view_month_navigation(self):
        self.client.force_login(self.user)
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=12")
        self.assertEqual(resp.status_code, 200)

    def test_calendar_view_prev_next_context(self):
        self.client.force_login(self.user)
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=1")
        self.assertEqual(resp.context["prev_year"], 2025)
        self.assertEqual(resp.context["prev_month"], 12)
        self.assertEqual(resp.context["next_year"], 2026)
        self.assertEqual(resp.context["next_month"], 2)

    def test_calendar_view_month_name(self):
        self.client.force_login(self.user)
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=1")
        self.assertEqual(resp.context["month_name"], "January")
        resp = self.client.get(f"{url}?year=2026&month=12")
        self.assertEqual(resp.context["month_name"], "December")

    def test_calendar_view_shows_today_highlight(self):
        self.client.force_login(self.user)
        url = reverse("smart_dashboard:calendar_view")
        today = timezone.localdate()
        resp = self.client.get(f"{url}?year={today.year}&month={today.month}")
        self.assertEqual(resp.context["today"], today)

    def test_calendar_view_shows_holidays(self):
        self.client.force_login(self.user)
        h = Holiday.objects.create(
            name="Test Holiday",
            date=date(2026, 6, 15),
            holiday_type="national",
            is_active=True,
        )
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=6")
        self.assertIn(h, resp.context["holidays"])

    def test_calendar_view_shows_festivals(self):
        self.client.force_login(self.user)
        f = Festival.objects.create(
            name="Test Festival",
            date=date(2026, 6, 15),
            festival_type="religious",
            icon_category="diwali",
            is_active=True,
        )
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=6")
        self.assertIn(f, resp.context["festivals"])

    def test_calendar_view_excludes_inactive(self):
        self.client.force_login(self.user)
        Holiday.objects.create(
            name="Inactive Holiday",
            date=date(2026, 6, 15),
            holiday_type="national",
            is_active=False,
        )
        Festival.objects.create(
            name="Inactive Festival",
            date=date(2026, 6, 15),
            festival_type="religious",
            is_active=False,
        )
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=6")
        self.assertEqual(len(resp.context["holidays"]), 0)
        self.assertEqual(len(resp.context["festivals"]), 0)

    def test_calendar_view_shows_events(self):
        self.client.force_login(self.user)
        now = timezone.now().replace(year=2026, month=6, day=15, hour=10, minute=0, second=0, microsecond=0)
        ev = CalendarEvent.objects.create(
            user=self.user,
            title="June Event",
            start_datetime=now,
            end_datetime=now + timedelta(hours=2),
        )
        url = reverse("smart_dashboard:calendar_view")
        resp = self.client.get(f"{url}?year=2026&month=6")
        self.assertIn(ev, resp.context["events"])


class HolidayListViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="test@example.com", username="testuser", password="pass12345")
        UserProfile.objects.get_or_create(user=self.user, defaults={"full_name": "Test User"})

    def test_holiday_list_view(self):
        self.client.force_login(self.user)
        Holiday.objects.create(name="Holiday 1", date=date(2026, 12, 1), holiday_type="national", is_active=True)
        url = reverse("smart_dashboard:holiday_list")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "smart_dashboard/holiday_list.html")


class DashboardDataAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="test@example.com", username="testuser", password="pass12345")
        UserProfile.objects.get_or_create(user=self.user, defaults={"full_name": "Test User"})

    def test_dashboard_data_api_includes_festivals(self):
        self.client.force_login(self.user)
        today = timezone.localdate()
        Festival.objects.create(
            name="Upcoming Festival",
            date=today + timedelta(days=10),
            festival_type="religious",
            is_active=True,
        )
        url = reverse("smart_dashboard:dashboard_data_api")
        resp = self.client.get(url)
        data = json.loads(resp.content)
        self.assertIn("festivals", data)
        self.assertEqual(len(data["festivals"]), 1)
        self.assertEqual(data["festivals"][0]["name"], "Upcoming Festival")

    def test_dashboard_data_api_includes_holiday_type(self):
        self.client.force_login(self.user)
        today = timezone.localdate()
        Holiday.objects.create(
            name="Upcoming Holiday",
            date=today + timedelta(days=10),
            holiday_type="state",
            is_active=True,
        )
        url = reverse("smart_dashboard:dashboard_data_api")
        resp = self.client.get(url)
        data = json.loads(resp.content)
        self.assertEqual(data["holidays"][0]["holiday_type"], "state")