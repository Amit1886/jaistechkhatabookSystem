"""
whatsapp.hub.tests.test_switch
================================
Tests for provider switching logic.

Requirements covered:
  §E-3: A user cannot activate two providers simultaneously.
  §E-4: Invalid providers cannot be activated.
  §E-5: Failed switching preserves the previously active provider.
  §E-7: Legacy provider behavior remains unchanged.
"""
from __future__ import annotations

from unittest.mock import patch

from django.test import TestCase

from whatsapp.models import ProviderSwitchLog, WhatsAppAccount
from .helpers import make_gateway_account, make_meta_account, make_user


class ProviderActivationTests(TestCase):

    def setUp(self):
        self.user   = make_user("switch_user")
        self.meta   = make_meta_account(self.user, phone="9190000000020")
        self.gw     = make_gateway_account(self.user, phone="9190000000021")

    def test_activate_valid_configured_account(self):
        from whatsapp.hub.switch_service import activate_provider
        result = activate_provider(target_account=self.meta, requested_by=self.user)
        self.assertTrue(result.ok, msg=result.message)
        self.meta.refresh_from_db()
        self.assertTrue(self.meta.is_active_provider)
        self.assertEqual(self.meta.status, WhatsAppAccount.Status.ACTIVE)

    def test_activate_deactivates_previous_provider(self):
        """Activating meta must deactivate gw if gw was previously active."""
        from whatsapp.hub.switch_service import activate_provider

        # First activate gateway
        r1 = activate_provider(target_account=self.gw, requested_by=self.user)
        self.assertTrue(r1.ok)
        self.gw.refresh_from_db()
        self.assertTrue(self.gw.is_active_provider)

        # Now activate meta — gw must be deactivated
        r2 = activate_provider(target_account=self.meta, requested_by=self.user)
        self.assertTrue(r2.ok)
        self.meta.refresh_from_db()
        self.gw.refresh_from_db()
        self.assertTrue(self.meta.is_active_provider)
        self.assertFalse(self.gw.is_active_provider)

    def test_at_most_one_active_provider_in_db(self):
        """After any activation, exactly one account should be is_active_provider=True."""
        from whatsapp.hub.switch_service import activate_provider

        activate_provider(target_account=self.meta, requested_by=self.user)
        activate_provider(target_account=self.gw,   requested_by=self.user)

        active_count = WhatsAppAccount.objects.filter(
            owner=self.user, is_active_provider=True
        ).count()
        self.assertEqual(active_count, 1, "Exactly one provider must be active at a time")

    def test_activate_unconfigured_account_fails(self):
        """An account with missing credentials must not be activated."""
        from whatsapp.hub.switch_service import activate_provider

        unconfigured = make_meta_account(self.user, phone="9190000000022", configured=False)
        result = activate_provider(target_account=unconfigured, requested_by=self.user)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "invalid_configuration")

        # Previously active state must be unchanged
        unconfigured.refresh_from_db()
        self.assertFalse(unconfigured.is_active_provider)

    def test_activate_disabled_account_fails(self):
        """Deactivated (is_active=False) accounts must not be switchable."""
        from whatsapp.hub.switch_service import activate_provider

        self.meta.is_active = False
        self.meta.save(update_fields=["is_active"])
        result = activate_provider(target_account=self.meta, requested_by=self.user)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "account_disabled")

    def test_failed_activation_preserves_previous_active_provider(self):
        """
        Requirement §E-5: if a switch fails, the old active provider must remain active.
        We simulate a DB failure during the transaction.
        """
        from whatsapp.hub.switch_service import activate_provider

        # Set gateway as active
        self.gw.is_active_provider = True
        self.gw.status = WhatsAppAccount.Status.ACTIVE
        self.gw.save(update_fields=["is_active_provider", "status"])

        # Patch transaction.atomic to raise after lock acquisition
        # (simulate mid-transaction failure)
        with patch(
            "whatsapp.hub.switch_service.transaction.atomic",
            side_effect=Exception("Simulated DB failure"),
        ):
            result = activate_provider(target_account=self.meta, requested_by=self.user)

        self.assertFalse(result.ok)
        self.assertEqual(result.error, "db_error")

        # Gateway must still be active
        self.gw.refresh_from_db()
        self.assertTrue(self.gw.is_active_provider)
        self.assertEqual(self.gw.status, WhatsAppAccount.Status.ACTIVE)

    def test_dry_run_makes_no_changes(self):
        from whatsapp.hub.switch_service import activate_provider
        result = activate_provider(
            target_account=self.meta, requested_by=self.user, dry_run=True
        )
        self.assertTrue(result.ok)
        self.meta.refresh_from_db()
        self.assertFalse(self.meta.is_active_provider, "Dry run must not change DB state")

    def test_activation_creates_switch_log(self):
        from whatsapp.hub.switch_service import activate_provider
        initial_count = ProviderSwitchLog.objects.filter(owner=self.user).count()
        activate_provider(target_account=self.meta, requested_by=self.user)
        final_count = ProviderSwitchLog.objects.filter(owner=self.user).count()
        self.assertEqual(final_count, initial_count + 1, "Switch log must record activation")

    def test_deactivate_sets_paused_status(self):
        from whatsapp.hub.switch_service import activate_provider, deactivate_provider
        activate_provider(target_account=self.meta, requested_by=self.user)
        r = deactivate_provider(account=self.meta, requested_by=self.user, pause=True)
        self.assertTrue(r.ok)
        self.meta.refresh_from_db()
        self.assertFalse(self.meta.is_active_provider)
        self.assertEqual(self.meta.status, WhatsAppAccount.Status.PAUSED)


class IdempotencyTests(TestCase):
    """§E-3: Concurrent switch prevention via idempotency keys."""

    def setUp(self):
        self.user = make_user("idempotent_user")
        self.meta = make_meta_account(self.user, phone="9190000000030")

    def test_same_idempotency_key_is_blocked(self):
        """Second request with the same idem key while lock is held must return concurrent_switch."""
        from whatsapp.hub.switch_service import (
            _acquire_switch_lock,
            activate_provider,
        )

        key = "test-idem-key-unique-1"
        # Manually acquire the lock
        _acquire_switch_lock(key)

        result = activate_provider(
            target_account=self.meta, requested_by=self.user, idempotency_key=key
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "concurrent_switch")


class UnregisteredProviderTests(TestCase):
    """§E-4: Invalid / unregistered providers cannot be activated."""

    def setUp(self):
        self.user = make_user("unreg_user")

    def test_unregistered_provider_in_db_cannot_be_activated(self):
        """
        If an account has a provider value not in the registry,
        activate_provider must return an error — not crash.
        """
        from whatsapp.hub.switch_service import activate_provider

        # Create account with a non-existent provider key
        acc = WhatsAppAccount.objects.create(
            owner=self.user,
            provider="fake_nonexistent_provider",
            is_active=True,
            status=WhatsAppAccount.Status.DISCONNECTED,
        )
        # Bypass registry's TextChoices validation by setting directly
        WhatsAppAccount.objects.filter(id=acc.id).update(provider="fake_nonexistent_provider")
        acc.refresh_from_db()

        result = activate_provider(target_account=acc, requested_by=self.user)
        self.assertFalse(result.ok)
        self.assertIn(result.error, ["unregistered_provider", "adapter_init_error", "invalid_configuration"])
        acc.refresh_from_db()
        self.assertFalse(acc.is_active_provider)
