import unittest
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Expense, ExpenseCategory, LedgerEntry
from khataapp.models import CreditAccount, Party
from saas.utils.permissions import (
    LEGACY_PERMISSION_MISSING,
    canonical_permission_key,
    legacy_permission_value,
    permission_key_spellings,
)


class LoginWorkspaceSelectionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.privileged_user = User.objects.create_superuser(
            email="workspace-admin@example.test",
            username="workspace-admin",
            mobile="9000000999",
            password="test-password-not-a-real-secret",
        )

    def _otp_session(self, role):
        session = self.client.session
        session["otp_user_id"] = self.privileged_user.id
        session["otp_purpose"] = "login"
        session["login_selected_role"] = role
        session.save()

    @override_settings(OTP_BYPASS=True)
    def test_privileged_user_selecting_user_reaches_standard_dashboard(self):
        self._otp_session("user")

        response = self.client.get(reverse("accounts:verify_otp"))

        self.assertRedirects(response, reverse("accounts:dashboard"), fetch_redirect_response=False)

    @override_settings(OTP_BYPASS=True)
    def test_privileged_user_selecting_admin_reaches_superadmin(self):
        self._otp_session("admin")
        session = self.client.session
        session["post_otp_redirect"] = "/superadmin/"
        session.save()

        response = self.client.get(reverse("accounts:verify_otp"))

        self.assertRedirects(response, "/superadmin/", fetch_redirect_response=False)


class SignupUserLimitTests(TestCase):
    @override_settings(MAX_TEST_USERS=1)
    def test_signup_blocked_after_limit(self):
        User = get_user_model()
        User.objects.create_user(
            email="u1@example.com",
            password="pass12345",
            username="u1",
            mobile="9000000001",
        )

        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "email": "u2@example.com",
                "username": "u2",
                "mobile": "9000000002",
                "password": "pass12345X",
            },
            follow=False,
            secure=True,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])

    @override_settings(MAX_TEST_USERS=1, DESKTOP_MODE=True, OTP_BYPASS=True)
    def test_signup_allowed_in_desktop_mode_even_after_limit(self):
        User = get_user_model()
        User.objects.create_user(
            email="u1@example.com",
            password="pass12345",
            username="u1",
            mobile="9000000001",
        )

        resp = self.client.post(
            reverse("accounts:signup"),
            {
                "email": "u2@example.com",
                "username": "u2",
                "mobile": "9000000002",
                "password": "pass12345X",
            },
            follow=False,
            secure=True,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], reverse("accounts:dashboard"))


    def _signup_payload(self, email, username, mobile, password="pass12345X"):
        return {
            "email": email,
            "username": username,
            "mobile": mobile,
            "password": password,
        }

    @override_settings(MAX_TEST_USERS=10)
    def test_signup_below_limit_allows_normal_web_signup(self):
        resp = self.client.post(
            reverse("accounts:signup"),
            self._signup_payload("below@example.com", "below_limit", "9000000009"),
            follow=False,
            secure=True,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], reverse("accounts:verify_otp"))

    @override_settings(MAX_TEST_USERS=1)
    def test_signup_blocked_after_limit_ajax(self):
        User = get_user_model()
        User.objects.create_user(
            email="u1@example.com",
            password="pass12345X",
            username="u1",
            mobile="9000000001",
        )

        resp = self.client.post(
            reverse("accounts:signup"),
            self._signup_payload("u2@example.com", "u2", "9000000002"),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            secure=True,
        )
        self.assertEqual(resp.status_code, 403)
        self.assertJSONEqual(
            resp.content,
            {"ok": False, "message": "Signup disabled: testing limit reached (1 users)."},
        )

    @override_settings(MAX_TEST_USERS=1)
    def test_agent_signup_blocked_after_limit(self):
        User = get_user_model()
        User.objects.create_user(
            email="agent1@example.com",
            password="pass12345X",
            username="agent1",
            mobile="9000000011",
        )

        resp = self.client.post(
            reverse("accounts:agent_signup"),
            {
                "email": "agent2@example.com",
                "username": "agent2",
                "mobile": "9000000012",
                "password": "pass12345X",
            },
            follow=False,
            secure=True,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])


class CustomerCreationConsistencyTests(TestCase):
    def test_dashboard_customer_create_routes_to_canonical_crm_form(self):
        User = get_user_model()
        user = User.objects.create_user(
            email="customer-owner@example.com",
            username="customer_owner",
            mobile="9000000105",
            password="pass12345X",
            is_active=True,
        )

        self.client.force_login(user)
        resp = self.client.get(reverse("accounts:customer_create"), secure=True)

        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], reverse("crm:customer_create"))

    def test_party_form_includes_business_fields_needed_for_customer_and_supplier_records(self):
        from khataapp.forms import PartyForm

        form = PartyForm()
        for field_name in [
            "name",
            "party_type",
            "mobile",
            "email",
            "gst",
            "address",
            "pincode_text",
            "whatsapp_number",
            "sms_number",
            "upi_id",
            "bank_account_number",
            "credit_period",
            "is_premium",
        ]:
            self.assertIn(field_name, form.fields)


class PasswordLoginTests(TestCase):
    def test_password_login_authenticates_by_email_username_field(self):
        User = get_user_model()
        User.objects.create_user(
            email="user@example.com",
            password="pass12345",
            username="not-an-email",
            mobile="9000000099",
            is_active=True,
        )

        resp = self.client.post(
            reverse("accounts:login"),
            {"identifier": "user@example.com", "password": "pass12345"},
            follow=False,
            secure=True,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], reverse("accounts:dashboard"))

    @unittest.skip("create_default_superadmin signal was removed for security")
    def test_default_admin_password_is_reset_to_standard_dev_seed(self):
        from accounts.signals import create_default_superadmin

        User = get_user_model()
        user, created = User.objects.get_or_create(
            email="admin@example.com",
            defaults={"username": "admin", "is_active": True, "is_staff": False, "is_superuser": False},
        )
        user.set_password("wrong-password")
        user.save(update_fields=["password", "is_active", "is_staff", "is_superuser"])

        create_default_superadmin(sender=None)
        user.refresh_from_db()

        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("Admin@123"))


class LedgerEntryBalanceRecalcTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="owner@example.com",
            password="pass12345",
            username="owner",
            mobile="9000000100",
        )
        self.party = Party.objects.create(owner=self.user, name="P1", party_type="customer")
        self.account = CreditAccount.objects.create(party=self.party, user=self.user, credit_limit=0, outstanding=0)

    def test_update_running_balance_does_not_recurse(self):
        e1 = LedgerEntry.objects.create(
            account=self.account,
            party=self.party,
            amount=Decimal("100.00"),
            txn_type="credit",
        )
        e2 = LedgerEntry.objects.create(
            account=self.account,
            party=self.party,
            amount=Decimal("40.00"),
            txn_type="debit",
        )
        e1.refresh_from_db()
        e2.refresh_from_db()

        # Running = +100 - 40
        self.assertEqual(e1.balance, Decimal("100.00"))
        self.assertEqual(e2.balance, Decimal("60.00"))


class DashboardSmartCardTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="owner@example.com",
            password="pass12345",
            username="owner",
            mobile="9000000100",
        )

    def test_dashboard_renders_smart_card(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(resp.status_code, 200)
        # Core smart card structure
        self.assertContains(resp, "smartInfoCenter")
        self.assertContains(resp, "smartGreeting")
        self.assertContains(resp, "smartClockTime")
        self.assertContains(resp, "smartClockDay")
        self.assertContains(resp, "smartClockDate")
        self.assertContains(resp, "smart-mini-bar")
        self.assertContains(resp, "smart-mini-weather")
        self.assertContains(resp, "smart-mini-calendar")
        self.assertContains(resp, "smart-mini-leave")
        self.assertContains(resp, "smart-mini-notify")
        self.assertContains(resp, "smartExpandToggle")
        # Timezone is projected to the client
        self.assertContains(resp, "data-project-timezone=")

    def test_dashboard_context_has_project_timezone(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["project_timezone"], "Asia/Kolkata")


class ExpenseListTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="finance@example.com",
            username="finance",
            mobile="9000000200",
        )
        self.category = ExpenseCategory.objects.create(name="Travel", created_by=self.user)
        self.expense = Expense.objects.create(
            expense_number="EXP-1001",
            expense_date="2025-01-15",
            category=self.category,
            description="Fuel for field visit",
            amount_paid=Decimal("2500.00"),
            vendor_name="Petrol Hub",
            invoice_number="INV-120",
            payment_mode=Expense.PaymentMode.CASH,
            approval_status=Expense.ApprovalStatus.APPROVED,
            created_by=self.user,
        )
        self.other_expense = Expense.objects.create(
            expense_number="EXP-1002",
            expense_date="2025-01-20",
            category=self.category,
            description="Office stationery",
            amount_paid=Decimal("450.00"),
            vendor_name="Office Mart",
            invoice_number="INV-333",
            payment_mode=Expense.PaymentMode.UPI,
            approval_status=Expense.ApprovalStatus.SUBMITTED,
            created_by=self.user,
        )

    def test_expense_list_filters_by_text(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("accounts:expense_list"), {"q": "field"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context["page_obj"].object_list), [self.expense])

    def test_expense_csv_export_works(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("accounts:expense_list"), {"export": "csv"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/csv")
        content = resp.content.decode("utf-8")
        self.assertIn("Expense Number", content)
        self.assertIn("EXP-1001", content)
        self.assertIn("Petrol Hub", content)


# ---------------------------------------------------------------------------
# Phase 1A / finding N1 -- dotted vs underscored `permissions_json` keys.
#
# `permissions_json` is written by several independent code paths that disagree
# on the key spelling (dotted by billing/hierarchy, both spellings by khataapp,
# underscored by the enterprise_control seed commands).  `User.has_permission()`
# only ever canonicalized the *asked* key, so a dotted stored key was invisible
# and the billing "Allow-list permissions" toggles were inert, while the
# near-identical field-agent toggles worked.
#
# These tests pin the spelling behaviour of one shared read path
# (`saas.utils.permissions.legacy_permission_value`).  They deliberately do NOT
# touch precedence: the legacy overlay is still consulted before the APGS layer,
# before the hard-coded role defaults and before Django permissions, so F9 / F10
# remain open by design in this phase.
# ---------------------------------------------------------------------------

# Exactly the nine toggles written by `billing.views.users_edit` (dotted only).
BILLING_SUBUSER_TOGGLES = [
    "portal.view_invoices",
    "portal.view_reports",
    "portal.place_orders",
    "portal.make_payments",
    "billing.user.view_reports",
    "billing.user.manage_billing",
    "billing.user.manage_subusers",
    "billing.user.manage_locations",
    "billing.user.manage_api_keys",
]

# Dotted toggles written by `khataapp.views._save_agent_access_controls`.
AGENT_TOGGLES = [
    "billing.role.field_agent",
    "portal.view_invoices",
    "portal.view_reports",
    "portal.make_payments",
    "billing.user.view_reports",
    "billing.user.manage_locations",
]

# Non-permission entries overloaded onto the same JSON column.
NON_PERMISSION_KEYS = [
    "allowed_ips",
    "blocked_ips",
    "require_trusted_device",
    "time_windows",
    "allowed_devices",
]


class CanonicalPermissionKeyHelperTests(TestCase):
    """Unit tests for the shared canonicalization helpers (no user rows)."""

    def test_dotted_keys_collapse_to_the_underscored_slug(self):
        self.assertEqual(
            canonical_permission_key("portal.view_invoices"), "portal_view_invoices"
        )
        self.assertEqual(
            canonical_permission_key("billing.user.manage_subusers"),
            "billing_user_manage_subusers",
        )

    def test_feature_keys_are_left_alone(self):
        self.assertEqual(canonical_permission_key("feature:field.agents"), "feature:field.agents")
        self.assertEqual(canonical_permission_key("feature.portal.supplier"), "feature.portal.supplier")

    def test_spellings_list_the_asked_key_first(self):
        self.assertEqual(
            permission_key_spellings("portal.view_invoices"),
            ("portal.view_invoices", "portal_view_invoices"),
        )

    def test_spellings_of_an_already_canonical_key_is_a_single_entry(self):
        self.assertEqual(permission_key_spellings("orders_view"), ("orders_view",))
        self.assertEqual(permission_key_spellings(""), ())

    def test_missing_key_returns_the_sentinel_not_none(self):
        self.assertIs(
            legacy_permission_value({"other_key": True}, "portal.view_invoices"),
            LEGACY_PERMISSION_MISSING,
        )

    def test_explicit_false_is_returned_not_the_missing_sentinel(self):
        self.assertIs(
            legacy_permission_value({"portal.view_invoices": False}, "portal.view_invoices"),
            False,
        )

    def test_non_dict_blob_is_missing(self):
        self.assertIs(legacy_permission_value(None, "portal.view_invoices"), LEGACY_PERMISSION_MISSING)
        self.assertIs(legacy_permission_value([1, 2], "portal.view_invoices"), LEGACY_PERMISSION_MISSING)

    def test_non_permission_keys_have_no_alias_spelling(self):
        for key in NON_PERMISSION_KEYS:
            self.assertEqual(permission_key_spellings(key), (key,))


class LegacyPermissionKeySpellingTests(TestCase):
    """`User.has_permission()` must read both spellings, without rewriting them."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="permkeys@example.com",
            password="pass12345",
            username="permkeys",
            mobile="9000000701",
        )

    def _with_blob(self, blob, *, primary_role=""):
        self.user.permissions_json = blob
        self.user.primary_role = primary_role
        self.user.save(update_fields=["permissions_json", "primary_role"])
        self.user.refresh_from_db()
        return self.user

    # -- spelling coverage -------------------------------------------------

    def test_dotted_only_storage_is_visible_when_asked_dotted(self):
        """The N1 core case: billing writes dotted, enforcement asked dotted."""
        self._with_blob({"portal.view_invoices": True})
        self.assertTrue(self.user.has_permission("portal.view_invoices"))

    def test_dotted_only_storage_is_visible_when_asked_underscored(self):
        self._with_blob({"portal.view_invoices": True})
        self.assertTrue(self.user.has_permission("portal_view_invoices"))

    def test_underscored_only_storage_is_visible_when_asked_dotted(self):
        """Pre-existing behaviour that must not regress."""
        self._with_blob({"portal_view_invoices": True})
        self.assertTrue(self.user.has_permission("portal.view_invoices"))

    def test_underscored_only_storage_is_visible_when_asked_underscored(self):
        self._with_blob({"portal_view_invoices": True})
        self.assertTrue(self.user.has_permission("portal_view_invoices"))

    def test_both_spellings_agreeing(self):
        self._with_blob({"portal.view_invoices": True, "portal_view_invoices": True})
        self.assertTrue(self.user.has_permission("portal.view_invoices"))
        self.assertTrue(self.user.has_permission("portal_view_invoices"))

    # -- conflicting values ------------------------------------------------

    def test_conflicting_spellings_the_asked_spelling_wins(self):
        """
        Documented conflict rule: the spelling the caller asked for wins, the
        other spelling is a compatibility fallback.  No current writer produces
        both spellings with different values (khataapp writes them in lockstep),
        so this only fixes an answer for hand-edited data.
        """
        self._with_blob({"portal.view_invoices": False, "portal_view_invoices": True})
        self.assertFalse(self.user.has_permission("portal.view_invoices"))
        self.assertTrue(self.user.has_permission("portal_view_invoices"))

        self._with_blob({"portal.view_invoices": True, "portal_view_invoices": False})
        self.assertTrue(self.user.has_permission("portal.view_invoices"))
        self.assertFalse(self.user.has_permission("portal_view_invoices"))

    # -- explicit False ----------------------------------------------------

    def test_explicit_false_is_not_treated_as_a_missing_key(self):
        """
        A stored False must short-circuit instead of falling through to the
        hard-coded role defaults / APGS / Django layers.
        """
        self._with_blob({"portal.view_invoices": False}, primary_role="billing")
        self.assertFalse(self.user.has_permission("portal.view_invoices"))

    def test_explicit_false_overrides_the_role_default(self):
        # Control: with no overlay the `billing` role default grants it.
        control = self._with_blob({}, primary_role="billing")
        self.assertTrue(control.has_permission("create_order"))

        user = self._with_blob({"create_order": False}, primary_role="billing")
        self.assertFalse(user.has_permission("create_order"))

    def test_explicit_false_is_recognised_in_the_other_spelling_too(self):
        user = self._with_blob({"create.order": False}, primary_role="billing")
        self.assertFalse(user.has_permission("create_order"))

    def test_absent_key_still_falls_through_to_the_role_default(self):
        user = self._with_blob({}, primary_role="billing")
        self.assertTrue(user.has_permission("create_order"))
        self.assertFalse(user.has_permission("portal.view_invoices"))

    # -- writer / reader parity -------------------------------------------

    def test_every_billing_subuser_toggle_is_enforceable(self):
        """
        The exact defect: `billing.views.users_edit` stores dotted keys only, so
        each toggle must be readable in both directions.
        """
        for key in BILLING_SUBUSER_TOGGLES:
            with self.subTest(key=key):
                granted = self._with_blob({key: True})
                self.assertTrue(granted.has_permission(key))
                self.assertTrue(granted.has_permission(key.replace(".", "_")))

                revoked = self._with_blob({key: False})
                self.assertFalse(revoked.has_permission(key))
                self.assertFalse(revoked.has_permission(key.replace(".", "_")))

    def test_every_field_agent_toggle_is_enforceable(self):
        for key in AGENT_TOGGLES:
            with self.subTest(key=key):
                granted = self._with_blob({key: True, key.replace(".", "_"): True})
                self.assertTrue(granted.has_permission(key))

                revoked = self._with_blob({key: False, key.replace(".", "_"): False})
                self.assertFalse(revoked.has_permission(key))

    # -- non-permission keys ----------------------------------------------

    def test_non_permission_keys_are_preserved_and_do_not_grant(self):
        blob = {
            "portal.view_invoices": True,
            "allowed_ips": ["10.0.0.0/8"],
            "blocked_ips": [],
            "require_trusted_device": True,
            "time_windows": {"mon": ["09:00", "18:00"]},
            "allowed_devices": ["device-1"],
        }
        user = self._with_blob(blob)

        self.assertTrue(user.has_permission("portal.view_invoices"))
        self.assertTrue(user.has_permission("portal_view_invoices"))
        # A toggle that is not present must not be granted by the security keys.
        self.assertFalse(user.has_permission("portal.place_orders"))
        # The overlay is read-only: nothing was rewritten, dropped or aliased.
        self.assertEqual(user.permissions_json, blob)

    def test_khataapp_perm_state_agrees_with_has_permission(self):
        """Both read paths must resolve every spelling identically."""
        from khataapp.views import _perm_state

        for blob in (
            {},
            {"portal.view_invoices": True},
            {"portal_view_invoices": True},
            {"portal.view_invoices": True, "portal_view_invoices": True},
            {"portal.view_invoices": False},
            {"portal_view_invoices": False},
            {"billing.user.manage_locations": True},
            {"billing_user_manage_locations": False},
        ):
            with self.subTest(blob=blob):
                self._with_blob(blob)
                for key in AGENT_TOGGLES:
                    self.assertEqual(
                        _perm_state(self.user, key),
                        self.user.has_permission(key),
                        msg=f"spelling disagreement for {key}",
                    )
