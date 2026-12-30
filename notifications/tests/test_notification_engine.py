from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from notifications.models import DeliveryLog, Notification, NotificationTemplate
from notifications.routing import ChannelRouter, InAppChannel
from notifications.services import NotificationService, notification_service


def _make_user(**kwargs):
    User = get_user_model()
    return User.objects.create_user(
        email=kwargs.get("email", "user@example.com"),
        password=kwargs.get("password", "pass12345"),
        username=kwargs.get("username", "testuser"),
        mobile=kwargs.get("mobile", "9000000000"),
        is_staff=kwargs.get("is_staff", True),
    )


class NotificationServiceTests(TestCase):
    def setUp(self):
        self.user = _make_user()
        self.service = NotificationService()

    def test_send_creates_notification(self):
        n = self.service.send(
            recipient=self.user,
            title="Hello",
            message="World",
            type="info",
            priority="high",
            source="test",
        )
        self.assertEqual(n.title, "Hello")
        self.assertEqual(n.message, "World")
        self.assertEqual(n.type, Notification.Type.INFO)
        self.assertEqual(n.priority, Notification.Priority.HIGH)
        self.assertEqual(n.status, Notification.Status.QUEUED)
        self.assertEqual(n.recipient_id, self.user.id)
        # In-app delivery log created.
        self.assertTrue(
            DeliveryLog.objects.filter(
                notification=n, channel=DeliveryLog.Channel.IN_APP
            ).exists()
        )

    def test_send_supports_all_types(self):
        for type_value in Notification.Type.values:
            n = self.service.send(
                recipient=self.user,
                title="t",
                type=type_value,
            )
            self.assertEqual(n.type, type_value)

    def test_send_supports_all_priorities(self):
        for priority_value in Notification.Priority.values:
            n = self.service.send(
                recipient=self.user,
                title="t",
                priority=priority_value,
            )
            self.assertEqual(n.priority, priority_value)

    def test_send_unknown_type_defaults_to_info(self):
        n = self.service.send(recipient=self.user, title="t", type="bogus")
        self.assertEqual(n.type, Notification.Type.INFO)

    def test_send_unknown_priority_defaults_to_medium(self):
        n = self.service.send(recipient=self.user, title="t", priority="bogus")
        self.assertEqual(n.priority, Notification.Priority.MEDIUM)

    def test_dedupe_key_prevents_duplicates(self):
        n1 = self.service.send(
            recipient=self.user,
            title="Dup",
            dedupe_key="order:123:created",
        )
        n2 = self.service.send(
            recipient=self.user,
            title="Dup",
            dedupe_key="order:123:created",
        )
        self.assertEqual(n1.id, n2.id)
        self.assertEqual(
            Notification.objects.filter(recipient=self.user).count(), 1
        )

    def test_dedupe_key_different_keys_creates_two(self):
        self.service.send(recipient=self.user, title="A", dedupe_key="k1")
        self.service.send(recipient=self.user, title="B", dedupe_key="k2")
        self.assertEqual(
            Notification.objects.filter(recipient=self.user).count(), 2
        )

    def test_template_rendering(self):
        template = NotificationTemplate.objects.create(
            code="order_created",
            name="Order Created",
            type=Notification.Type.SUCCESS,
            priority=Notification.Priority.HIGH,
            title_template="Order {order_id} confirmed",
            body_template="Total: {total}",
            action_url_template="/orders/{order_id}",
        )
        n = self.service.send(
            recipient=self.user,
            template=template,
            template_context={"order_id": "ORD-1", "total": "100"},
        )
        self.assertEqual(n.title, "Order ORD-1 confirmed")
        self.assertEqual(n.message, "Total: 100")
        self.assertEqual(n.action_url, "/orders/ORD-1")
        self.assertEqual(n.type, Notification.Type.SUCCESS)
        self.assertEqual(n.priority, Notification.Priority.HIGH)

    def test_template_by_code_lookup(self):
        NotificationTemplate.objects.create(
            code="reminder_code",
            name="Reminder",
            type=Notification.Type.REMINDER,
            title_template="Remind {name}",
            body_template="Body",
        )
        n = self.service.send(
            recipient=self.user,
            template="reminder_code",
            template_context={"name": "Alice"},
        )
        self.assertEqual(n.title, "Remind Alice")
        self.assertEqual(n.type, Notification.Type.REMINDER)

    def test_scheduled_at_is_stored(self):
        when = timezone.now() + timedelta(hours=2)
        n = self.service.send(
            recipient=self.user,
            title="Scheduled",
            scheduled_at=when,
        )
        n.refresh_from_db()
        self.assertEqual(n.scheduled_at, when)

    def test_mark_read(self):
        n = self.service.send(recipient=self.user, title="X")
        self.assertIsNone(n.read_at)
        self.service.mark_read(n)
        n.refresh_from_db()
        self.assertIsNotNone(n.read_at)

    def test_mark_all_read(self):
        self.service.send(recipient=self.user, title="A")
        self.service.send(recipient=self.user, title="B")
        updated = self.service.mark_all_read(self.user)
        self.assertEqual(updated, 2)

    def test_cancel(self):
        n = self.service.send(recipient=self.user, title="C")
        self.service.cancel(n, reason="nope")
        n.refresh_from_db()
        self.assertEqual(n.status, Notification.Status.CANCELLED)

    def test_send_many(self):
        payloads = [
            dict(recipient=self.user, title=f"N{i}") for i in range(3)
        ]
        results = self.service.send_many(payloads)
        self.assertEqual(len(results), 3)
        self.assertEqual(
            Notification.objects.filter(recipient=self.user).count(), 3
        )

    def test_entity_fields(self):
        n = self.service.send(
            recipient=self.user,
            title="E",
            source="order_service",
            entity_type="Order",
            entity_id="ORD-9",
            action_url="/orders/ORD-9",
        )
        self.assertEqual(n.source, "order_service")
        self.assertEqual(n.entity_type, "Order")
        self.assertEqual(n.entity_id, "ORD-9")
        self.assertEqual(n.action_url, "/orders/ORD-9")

    def test_data_field(self):
        n = self.service.send(
            recipient=self.user,
            title="D",
            data={"k": "v", "n": 1},
        )
        self.assertEqual(n.data, {"k": "v", "n": 1})

    def test_custom_channels(self):
        router = ChannelRouter(channels=[])
        service = NotificationService(router=router)
        n = service.send(
            recipient=self.user,
            title="No channels",
            channels=[],
        )
        self.assertFalse(DeliveryLog.objects.filter(notification=n).exists())

    def test_in_app_channel_creates_sent_log(self):
        router = ChannelRouter()
        n = router.route(
            Notification.objects.create(
                recipient=self.user, title="R", type="info"
            )
        )
        self.assertEqual(len(n), 1)
        log = n[0]
        self.assertEqual(log.channel, DeliveryLog.Channel.IN_APP)
        self.assertEqual(log.status, DeliveryLog.Status.SENT)

    def test_singleton_service_instance(self):
        self.assertIsInstance(notification_service, NotificationService)