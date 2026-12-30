import inspect

from django.contrib.auth import get_user_model
from django.db.models.signals import post_migrate
from django.test import TestCase

import accounts.apps as accounts_apps
import accounts.signals as accounts_signals


class SuperadminProvisioningRemovedTests(TestCase):
    """Verify automatic default superadmin provisioning and password resets are removed."""

    def test_create_default_superadmin_removed_from_signals(self):
        self.assertFalse(hasattr(accounts_signals, "create_default_superadmin"))

    def test_post_migrate_has_no_accounts_receiver(self):
        receiver_funcs = [
            item[1]() for item in post_migrate.receivers if item[1]() is not None
        ]
        accounts_receivers = [
            fn
            for fn in receiver_funcs
            if getattr(fn, "__module__", "").startswith("accounts.")
        ]
        self.assertEqual(accounts_receivers, [])

    def test_accounts_app_config_has_no_auto_create_superuser(self):
        src = inspect.getsource(accounts_apps.AccountsConfig.ready)
        self.assertNotIn("AUTO_CREATE_SUPERUSER", src)
        self.assertNotIn("create_superuser", src)

    def test_existing_superuser_password_and_flags_unchanged(self):
        User = get_user_model()
        user = User.objects.create_superuser(
            username="isolated_test_admin",
            email="isolated_test_admin@example.com",
            password="StrongIsolatedTestPassword!99",
        )
        # Confirm no accounts post_migrate receiver exists to mutate this user
        receiver_modules = [
            getattr(item[1](), "__module__", "")
            for item in post_migrate.receivers
            if item[1]() is not None
        ]
        self.assertFalse(any(m.startswith("accounts.") for m in receiver_modules))

        user.refresh_from_db()
        self.assertTrue(user.check_password("StrongIsolatedTestPassword!99"))
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_active)
