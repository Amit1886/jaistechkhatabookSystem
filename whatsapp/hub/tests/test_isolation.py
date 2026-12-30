"""
whatsapp.hub.tests.test_isolation
===================================
Tests that Tenant A cannot access or modify Tenant B's provider configuration.

Requirement §E-1: Tenant A cannot access Tenant B's configuration.
"""
from __future__ import annotations

from django.test import TestCase
from django.urls import reverse

from whatsapp.models import WhatsAppAccount
from .helpers import make_meta_account, make_user


class TenantIsolationAPITests(TestCase):
    """
    All hub API endpoints must return 404 (not 403) when a user
    requests another tenant's account to avoid information leakage.
    """

    def setUp(self):
        self.user_a = make_user("tenant_a")
        self.user_b = make_user("tenant_b")
        self.acc_b  = make_meta_account(self.user_b, label="Tenant B Account", phone="9190000000099")
        self.client.force_login(self.user_a)

    # --- configs status endpoint ---

    def test_cannot_read_other_tenant_config_status(self):
        url = reverse("hub-config-status", kwargs={"account_id": self.acc_b.id})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404, "Tenant A must receive 404 for Tenant B's account")

    def test_cannot_read_other_tenant_capabilities(self):
        url = reverse("hub-config-capabilities", kwargs={"account_id": self.acc_b.id})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)

    def test_cannot_test_other_tenant_config(self):
        url = reverse("hub-config-test", kwargs={"account_id": self.acc_b.id})
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 404)

    def test_cannot_healthcheck_other_tenant_config(self):
        url = reverse("hub-config-healthcheck", kwargs={"account_id": self.acc_b.id})
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 404)

    def test_cannot_activate_other_tenant_config(self):
        url = reverse("hub-config-activate", kwargs={"account_id": self.acc_b.id})
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 404)

    def test_cannot_pause_other_tenant_config(self):
        url = reverse("hub-config-pause", kwargs={"account_id": self.acc_b.id})
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 404)

    def test_cannot_deactivate_other_tenant_config(self):
        url = reverse("hub-config-deactivate", kwargs={"account_id": self.acc_b.id})
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 404)

    # --- configs list must only show own accounts ---

    def test_configs_list_returns_only_own_accounts(self):
        own_acc = make_meta_account(self.user_a, label="My Account", phone="9190000000010")
        url = reverse("hub-configs-list")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        ids = [c["id"] for c in data["configs"]]
        self.assertIn(str(own_acc.id), ids, "Own account must appear in list")
        self.assertNotIn(str(self.acc_b.id), ids, "Other tenant's account must NOT appear in list")

    # --- audit log must only show own events ---

    def test_audit_log_scoped_to_own_tenant(self):
        from whatsapp.models import ProviderSwitchLog
        # Create a switch log for tenant B
        ProviderSwitchLog.objects.create(
            owner=self.user_b,
            event_type="activate",
            status="success",
            idempotency_key="test-idem-b",
        )
        url = reverse("hub-audit-log")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total"], 0, "Tenant A must see 0 events from Tenant B's log")

    # --- unauthenticated access must be blocked ---

    def test_unauthenticated_cannot_list_configs(self):
        self.client.logout()
        url = reverse("hub-configs-list")
        resp = self.client.get(url)
        # DRF returns 403 for unauthenticated when using SessionAuthentication
        self.assertIn(resp.status_code, [401, 403])


class TenantIsolationServiceTests(TestCase):
    """Service-layer isolation tests (bypass HTTP layer)."""

    def setUp(self):
        self.user_a = make_user("svc_tenant_a")
        self.user_b = make_user("svc_tenant_b")
        self.acc_b  = make_meta_account(self.user_b, phone="9190000000098")

    def test_activate_provider_rejects_wrong_owner(self):
        from whatsapp.hub.switch_service import activate_provider
        result = activate_provider(target_account=self.acc_b, requested_by=self.user_a)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "owner_mismatch")
        # Ensure account was NOT activated
        self.acc_b.refresh_from_db()
        self.assertFalse(self.acc_b.is_active_provider)

    def test_deactivate_provider_rejects_wrong_owner(self):
        from whatsapp.hub.switch_service import deactivate_provider
        result = deactivate_provider(account=self.acc_b, requested_by=self.user_a)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "owner_mismatch")
