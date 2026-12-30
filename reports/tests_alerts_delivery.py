from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from billing.models import Plan, Subscription
from reports.models import ScheduledReportDelivery

User = get_user_model()


class AlertsAndScheduledDeliveryTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="sched_user_a",
            email="sched_a@example.com",
            password="Password@123",
        )
        self.user_b = User.objects.create_user(
            username="sched_user_b",
            email="sched_b@example.com",
            password="Password@123",
        )
        plan = Plan.objects.create(name="Alerts Test Plan", slug="alerts-test-plan")
        Subscription.objects.create(user=self.user_a, plan=plan, status="active")
        self.schedule_a = ScheduledReportDelivery.objects.create(
            owner=self.user_a,
            name="Daily P&L",
            frequency="daily",
            is_active=True,
        )

    def test_schedule_pause_resume_persistence(self):
        self.schedule_a.is_active = False
        self.schedule_a.save(update_fields=["is_active"])
        self.schedule_a.refresh_from_db()
        self.assertFalse(self.schedule_a.is_active)

        self.schedule_a.is_active = True
        self.schedule_a.save(update_fields=["is_active"])
        self.schedule_a.refresh_from_db()
        self.assertTrue(self.schedule_a.is_active)

    def test_cross_owner_schedule_toggle_rejected(self):
        client_b = Client()
        client_b.force_login(self.user_b)
        resp = client_b.post(f"/reports/delivery/schedules/{self.schedule_a.id}/toggle/")
        self.assertIn(resp.status_code, (302, 403, 404))
        self.schedule_a.refresh_from_db()
        self.assertTrue(self.schedule_a.is_active)


    def test_alert_acknowledge_and_cross_owner_isolation(self):
        from notifications.models import Notification

        alert = Notification.objects.create(
            recipient=self.user_a,
            title="Low Stock Synthetic Alert",
            message="Item A below min stock",
        )
        # Cross-owner acknowledge must fail (404/403) and keep read_at=None
        client_b = Client()
        client_b.force_login(self.user_b)
        resp_b = client_b.post(f"/reports/alerts/acknowledge/{alert.id}/")
        self.assertIn(resp_b.status_code, (302, 403, 404))
        alert.refresh_from_db()
        self.assertIsNone(alert.read_at)

        # Owner acknowledge succeeds and persists read_at
        from billing.models import Plan, Subscription
        from django.utils import timezone
        from datetime import timedelta
        plan, _ = Plan.objects.get_or_create(name="UAT Alert Plan", defaults={"price": 0})
        Subscription.objects.get_or_create(
            user=self.user_a,
            defaults={
                "plan": plan,
                "status": "active",
                "is_active": True,
                "end_date": timezone.now() + timedelta(days=30),
            },
        )
        client_a = Client()
        client_a.force_login(self.user_a)
        resp_a = client_a.post(f"/reports/alerts/acknowledge/{alert.id}/")
        self.assertEqual(resp_a.status_code, 200)
        alert.refresh_from_db()
        self.assertIsNotNone(alert.read_at)
