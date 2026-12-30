from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.platform.identity.models import Tenant, TenantMembership
from apps.platform.workforce.models import EmployeeProfile, TeamChannel


class TeamApiIsolationTests(APITestCase):
    """Team endpoints must never trust a client-selected tenant or sender."""

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="owner", email="owner-team-test@example.invalid", password="test-password")
        self.member = User.objects.create_user(username="member", email="member-team-test@example.invalid", password="test-password")
        self.other = User.objects.create_user(username="other", email="other-team-test@example.invalid", password="test-password")
        self.tenant = Tenant.objects.create(name="Alpha", slug="alpha", owner=self.owner)
        self.other_tenant = Tenant.objects.create(name="Beta", slug="beta", owner=self.other)
        TenantMembership.objects.create(tenant=self.tenant, user=self.owner, is_owner=True)
        TenantMembership.objects.create(tenant=self.tenant, user=self.member)
        TenantMembership.objects.create(tenant=self.other_tenant, user=self.other, is_owner=True)
        self.member_employee = EmployeeProfile.objects.create(
            tenant=self.tenant, user=self.member, employee_code="ALPHA-1"
        )
        self.other_employee = EmployeeProfile.objects.create(
            tenant=self.other_tenant, user=self.other, employee_code="BETA-1"
        )
        self.channel = TeamChannel.objects.create(tenant=self.tenant, name="Support")
        self.channel.members.add(self.member_employee)

    def test_member_cannot_list_another_tenant_channels(self):
        foreign = TeamChannel.objects.create(tenant=self.other_tenant, name="Private")
        self.client.force_authenticate(self.member)

        response = self.client.get(
            "/api/v1/platform/workforce/team-channels/",
            {"tenant": str(self.other_tenant.pk)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            str(foreign.pk),
            {str(row["id"]) for row in response.data["results"]},
        )

    def test_owner_cannot_create_channel_in_another_tenant_from_posted_data(self):
        self.client.force_authenticate(self.owner)

        response = self.client.post(
            "/api/v1/platform/workforce/team-channels/",
            {"tenant": str(self.other_tenant.pk), "name": "Owner channel", "members": []},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(str(response.data["tenant"]), str(self.tenant.pk))

    def test_member_can_only_post_to_a_channel_they_belong_to(self):
        private = TeamChannel.objects.create(tenant=self.tenant, name="Private")
        self.client.force_authenticate(self.member)

        denied = self.client.post(
            "/api/v1/platform/workforce/team-messages/",
            {"tenant": str(self.tenant.pk), "channel": str(private.pk), "sender": str(self.other_employee.pk), "message": "forged"},
            format="json",
        )
        allowed = self.client.post(
            "/api/v1/platform/workforce/team-messages/",
            {"tenant": str(self.other_tenant.pk), "channel": str(self.channel.pk), "sender": str(self.other_employee.pk), "message": "hello"},
            format="json",
        )

        self.assertEqual(denied.status_code, 403)
        self.assertEqual(allowed.status_code, 201)
        self.assertEqual(str(allowed.data["tenant"]), str(self.tenant.pk))
        self.assertEqual(str(allowed.data["sender"]), str(self.member_employee.pk))


