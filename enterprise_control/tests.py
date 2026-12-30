"""
Step 2B-A tests: Production-safe RBAC Write Engine.

These tests exercise ``enterprise_control.rbac_service`` — the canonical write
service for APGS permission overrides, bulk operations, resets, role/template
assignment, seller scoping, legacy compatibility, cache invalidation, and
authorization.

All DB-mutating tests use Django's TestCase test database.  The live database
is never touched by these tests.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase

from enterprise_control.rbac_service import (
    AssignRoleResult,
    BulkResult,
    ResetResult,
    SetPermissionResult,
    assign_role_template_to_user,
    bulk_set_user_permissions,
    reset_user_permissions,
    set_user_permission,
)
from saas.models import (
    PermissionNode,
    RoleTemplate,
    RoleTemplatePermission,
    UserPermissionGraph,
    UserPermissionOverride,
)

User = get_user_model()


class RbacWriteTestBase(TestCase):
    """
    Shared setUp: seed enterprise control data, create an admin actor and a
    plain member user under the admin.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )
        SeedCommand().handle()

    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="pass12345",
            username="admin",
            mobile="9990001001",
        )
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_staff", "is_superuser"])

        self.actor = User.objects.create_user(
            email="actor@example.com",
            password="pass12345",
            username="actor",
            mobile="9990002001",
        )
        self.actor.is_staff = True
        self.actor.is_superuser = True
        self.actor.save(update_fields=["is_staff", "is_superuser"])

        self.member = User.objects.create_user(
            email="member@example.com",
            password="pass12345",
            username="member",
            mobile="9990003001",
        )
        self.member.parent = self.actor
        self.member.save(update_fields=["parent"])

        # A permission node used across many tests.
        self.perm_orders_view = PermissionNode.objects.get(key="orders_view", is_active=True)
        self.perm_analytics_approve = PermissionNode.objects.get(key="analytics_approve", is_active=True)
        self.perm_billing_view = PermissionNode.objects.get(key="billing_view", is_active=True)

    def _count_overrides(self, user=None, seller=None):
        u = user or self.member
        qs = UserPermissionOverride.objects.filter(user=u)
        if seller is not None:
            qs = qs.filter(seller_id=getattr(seller, "id", seller))
        else:
            qs = qs.filter(seller__isnull=True)
        return qs.count()

    def _count_global_and_seller_overrides(self, user=None):
        u = user or self.member
        global_n = UserPermissionOverride.objects.filter(user=u, seller__isnull=True).count()
        seller_n = UserPermissionOverride.objects.filter(user=u, seller__isnull=False).count()
        return {"global": global_n, "seller": seller_n}


# ---------------------------------------------------------------------------
# 1-6: Individual permission toggle
# ---------------------------------------------------------------------------
class SetUserPermissionTests(RbacWriteTestBase):
    """Tests 1-6: individual permission toggle (allow/deny/none)."""

    # 1. none -> allow
    def test_01_none_to_allow(self):
        self.assertEqual(self._count_overrides(), 0)
        res = set_user_permission(
            self.member, self.perm_orders_view, "allow", actor=self.actor, note="test"
        )
        self.assertTrue(res.success)
        self.assertTrue(res.changed)
        self.assertEqual(res.old_effect, "none")
        self.assertEqual(res.new_effect, "allow")
        self.assertEqual(res.permission, "orders_view")
        self.assertIsNotNone(
            UserPermissionOverride.objects.get(
                user=self.member, seller__isnull=True, permission=self.perm_orders_view
            )
        )

    # 2. allow -> deny
    def test_02_allow_to_deny(self):
        UserPermissionOverride.objects.create(
            user=self.member, permission=self.perm_orders_view,
            effect=UserPermissionOverride.EFFECT_ALLOW, note="prior",
        )
        res = set_user_permission(self.member, self.perm_orders_view, "deny", actor=self.actor)
        self.assertTrue(res.success)
        self.assertTrue(res.changed)
        self.assertEqual(res.old_effect, "allow")
        self.assertEqual(res.new_effect, "deny")
        row = UserPermissionOverride.objects.get(
            user=self.member, seller__isnull=True, permission=self.perm_orders_view
        )
        self.assertEqual(row.effect, "deny")

    # 3. deny -> allow
    def test_03_deny_to_allow(self):
        UserPermissionOverride.objects.create(
            user=self.member, permission=self.perm_orders_view,
            effect=UserPermissionOverride.EFFECT_DENY, note="prior",
        )
        res = set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.assertTrue(res.success)
        self.assertTrue(res.changed)
        self.assertEqual(res.old_effect, "deny")
        self.assertEqual(res.new_effect, "allow")
        row = UserPermissionOverride.objects.get(
            user=self.member, seller__isnull=True, permission=self.perm_orders_view
        )
        self.assertEqual(row.effect, "allow")

    # 4. allow -> none removes row
    def test_04_allow_to_none_removes_row(self):
        UserPermissionOverride.objects.create(
            user=self.member, permission=self.perm_orders_view,
            effect=UserPermissionOverride.EFFECT_ALLOW, note="prior",
        )
        res = set_user_permission(self.member, self.perm_orders_view, "none", actor=self.actor)
        self.assertTrue(res.success)
        self.assertTrue(res.changed)
        self.assertEqual(res.old_effect, "allow")
        self.assertEqual(res.new_effect, "none")
        self.assertFalse(
            UserPermissionOverride.objects.filter(
                user=self.member, seller__isnull=True, permission=self.perm_orders_view
            ).exists()
        )

    # 5. deny -> none removes row
    def test_05_deny_to_none_removes_row(self):
        UserPermissionOverride.objects.create(
            user=self.member, permission=self.perm_orders_view,
            effect=UserPermissionOverride.EFFECT_DENY, note="prior",
        )
        res = set_user_permission(self.member, self.perm_orders_view, "none", actor=self.actor)
        self.assertTrue(res.success)
        self.assertTrue(res.changed)
        self.assertEqual(res.old_effect, "deny")
        self.assertEqual(res.new_effect, "none")
        self.assertFalse(
            UserPermissionOverride.objects.filter(
                user=self.member, seller__isnull=True, permission=self.perm_orders_view
            ).exists()
        )

    # 6. none remains no row
    def test_06_none_remains_no_row(self):
        res = set_user_permission(self.member, self.perm_orders_view, "none", actor=self.actor)
        self.assertTrue(res.success)
        self.assertFalse(res.changed)
        self.assertEqual(res.old_effect, "none")
        self.assertEqual(res.new_effect, "none")
        self.assertEqual(self._count_overrides(), 0)

    # 2A: effective state matches apgs_has_permission
    def test_23_allow_effective_matches_apgs(self):
        from saas.utils.apgs import apgs_has_permission

        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "orders_view"))

    def test_24_deny_beats_role(self):
        from saas.utils.apgs import apgs_has_permission

        # Give member a role that allows orders_view
        role = RoleTemplate.objects.get(key="customer", is_active=True)
        UserPermissionGraph.objects.create(
            user=self.member, role=role, seller=None,
            inherit_from_owner=False, is_active=True,
        )
        # Deny it explicitly
        set_user_permission(self.member, self.perm_orders_view, "deny", actor=self.actor)
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

    def test_25_allow_overrides_role_absence(self):
        from saas.utils.apgs import apgs_has_permission

        # Member has no role granting analytics_approve
        self.assertFalse(apgs_has_permission(self.member, "analytics_approve"))
        set_user_permission(self.member, self.perm_analytics_approve, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "analytics_approve"))

    # 27. setting none creates zero override rows
    def test_27_none_creates_zero_rows(self):
        set_user_permission(self.member, self.perm_orders_view, "none", actor=self.actor)
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.member).count(), 0)

    # Invalid effect
    def test_invalid_effect_rejected(self):
        with self.assertRaises(ValueError):
            set_user_permission(self.member, self.perm_orders_view, "maybe", actor=self.actor)

    # Inactive / non-existent permission rejected
    def test_inactive_permission_rejected(self):
        with self.assertRaises(ValueError):
            set_user_permission(self.member, "nonexistent_perm_12345", "allow", actor=self.actor)

    # Dotted key normalization
    def test_dotted_key_normalized(self):
        set_user_permission(self.member, "billing.view", "allow", actor=self.actor)
        self.assertEqual(self._count_overrides(), 1)
        row = UserPermissionOverride.objects.get(user=self.member, seller__isnull=True)
        self.assertEqual(row.permission.key, "billing_view")


# ---------------------------------------------------------------------------
# 7-11: Bulk operations
# ---------------------------------------------------------------------------
class BulkSetUserPermissionsTests(RbacWriteTestBase):
    """Tests 7-11: bulk allow/deny/reset, atomicity."""

    BULK_KEYS = ["billing_view", "billing_create", "orders_view", "orders_create"]

    # 7. bulk allow
    def test_07_bulk_allow(self):
        res = bulk_set_user_permissions(
            self.member, self.BULK_KEYS, "allow", actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertEqual(res.requested, 4)
        self.assertEqual(res.changed, 4)
        self.assertEqual(res.unchanged, 0)
        self.assertEqual(res.invalid, 0)
        self.assertEqual(self._count_overrides(), 4)
        for r in res.results:
            self.assertTrue(r["changed"])
            self.assertEqual(r["new_effect"], "allow")

    # 8. bulk deny
    def test_08_bulk_deny(self):
        res = bulk_set_user_permissions(
            self.member, self.BULK_KEYS, "deny", actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertEqual(res.changed, 4)
        self.assertEqual(self._count_overrides(), 4)
        for r in res.results:
            self.assertEqual(r["new_effect"], "deny")

    # 9. bulk reset
    def test_09_bulk_reset(self):
        bulk_set_user_permissions(self.member, self.BULK_KEYS, "allow", actor=self.actor)
        self.assertEqual(self._count_overrides(), 4)
        res = reset_user_permissions(
            self.member, self.BULK_KEYS, actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertEqual(res.requested, 4)
        self.assertEqual(res.removed, 4)
        self.assertEqual(self._count_overrides(), 0)

    # 10. invalid permission causes expected validation behavior
    def test_10_invalid_permission_rejected_atomically(self):
        with self.assertRaises(ValueError):
            bulk_set_user_permissions(
                self.member,
                ["billing_view", "totally_invalid_key_xyz"],
                "allow",
                actor=self.actor,
            )
        # Nothing should have been written.
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.member).count(), 0)

    # 11. bulk operation is atomic
    def test_11_bulk_atomic_on_failure(self):
        """
        If a DB write fails mid-bulk, the transaction.atomic() block must roll
        back ALL changes so no partial state is left behind.
        """
        # Let BOTH keys go through the create path so we can force a failure
        # on the second one and verify the first is rolled back.
        original_create = UserPermissionOverride.objects.create
        call_count = [0]

        def _failing_create(**kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return original_create(**kwargs)
            raise RuntimeError("simulated failure on 2nd create")

        with patch.object(
            UserPermissionOverride.objects, "create", side_effect=_failing_create
        ):
            with self.assertRaises(RuntimeError):
                bulk_set_user_permissions(
                    self.member, ["orders_view", "billing_view"], "allow", actor=self.actor
                )

        # Nothing should have been written — the first create was rolled back.
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.member).count(), 0)

    # Idempotency: bulk allow when already allow -> unchanged
    def test_bulk_idempotent_allow(self):
        bulk_set_user_permissions(self.member, ["orders_view"], "allow", actor=self.actor)
        res = bulk_set_user_permissions(self.member, ["orders_view"], "allow", actor=self.actor)
        self.assertTrue(res.success)
        self.assertEqual(res.changed, 0)
        self.assertEqual(res.unchanged, 1)

    # Effect "none" in bulk removes rows
    def test_bulk_none_removes_rows(self):
        bulk_set_user_permissions(self.member, self.BULK_KEYS, "allow", actor=self.actor)
        self.assertEqual(self._count_overrides(), 4)
        res = bulk_set_user_permissions(
            self.member, self.BULK_KEYS, "none", actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertEqual(res.changed, 4)
        self.assertEqual(self._count_overrides(), 0)


# ---------------------------------------------------------------------------
# 12-14: Role / template assignment
# ---------------------------------------------------------------------------
class AssignRoleTemplateTests(RbacWriteTestBase):
    """Tests 12-14: assigning existing RoleTemplate to a user."""

    # 12. assign existing RoleTemplate
    def test_12_assign_existing_role_template(self):
        role = RoleTemplate.objects.get(key="supplier", is_active=True)
        res = assign_role_template_to_user(self.member, role, actor=self.actor)
        self.assertTrue(res.success)
        self.assertEqual(res.role_template_key, "supplier")
        self.assertIsNotNone(res.user_permission_graph_id)

        graph = UserPermissionGraph.objects.get(id=res.user_permission_graph_id)
        self.assertEqual(graph.role_id, role.id)
        self.assertTrue(graph.is_active)
        self.assertEqual(graph.user_id, self.member.id)

    # 12b. assign by key string
    def test_12b_assign_by_key_string(self):
        res = assign_role_template_to_user(self.member, "customer", actor=self.actor)
        self.assertTrue(res.success)
        self.assertEqual(res.role_template_key, "customer")

    # 13. invalid / inactive template rejected
    def test_13_inactive_template_rejected(self):
        role = RoleTemplate.objects.create(key="inactive_test_role", label="Test Inactive", is_active=False)
        with self.assertRaises(ValueError):
            assign_role_template_to_user(self.member, role, actor=self.actor)

    def test_13b_nonexistent_template_rejected(self):
        with self.assertRaises(ValueError):
            assign_role_template_to_user(self.member, "nonexistent_role_xyz", actor=self.actor)

    # 14. existing overrides preserved
    def test_14_existing_overrides_preserved(self):
        # Create an explicit override
        UserPermissionOverride.objects.create(
            user=self.member, permission=self.perm_analytics_approve,
            effect=UserPermissionOverride.EFFECT_ALLOW, note="manual",
        )
        before = UserPermissionOverride.objects.filter(user=self.member).count()

        role = RoleTemplate.objects.get(key="supplier", is_active=True)
        assign_role_template_to_user(self.member, role, actor=self.actor)

        after = UserPermissionOverride.objects.filter(user=self.member).count()
        self.assertEqual(before, after)
        self.assertTrue(res_preserved := UserPermissionOverride.objects.filter(
            user=self.member, permission=self.perm_analytics_approve,
            effect=UserPermissionOverride.EFFECT_ALLOW
        ).exists())

    # 29. normal role assignment does not seed 86 override rows
    def test_29_no_override_seeding_on_role_assignment(self):
        total_nodes = PermissionNode.objects.filter(is_active=True).count()
        role = RoleTemplate.objects.get(key="supplier", is_active=True)
        assign_role_template_to_user(self.member, role, actor=self.actor)
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.member).count(), 0)
        # Sanity: there are active nodes
        self.assertGreater(total_nodes, 0)


# ---------------------------------------------------------------------------
# 15-18: Seller / tenant scope
# ---------------------------------------------------------------------------
class SellerScopeTests(RbacWriteTestBase):
    """Tests 15-18: global vs seller-scoped overrides."""

    def setUp(self):
        super().setUp()
        from vendors.models import Vendor

        self.vendor_a = Vendor.objects.create(
            owner=self.actor, name="Vendor A", subdomain="vendor-a-test"
        )
        self.vendor_b_owner = User.objects.create_user(
            email="vendor_b_owner@example.com",
            password="pass12345",
            username="vb_owner",
            mobile="9990004001",
        )
        self.vendor_b = Vendor.objects.create(
            owner=self.vendor_b_owner, name="Vendor B", subdomain="vendor-b-test"
        )

    # 15. global override works
    def test_15_global_override_works(self):
        res = set_user_permission(
            self.member, self.perm_orders_view, "allow", seller=None, actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertIsNone(res.seller_id)
        row = UserPermissionOverride.objects.get(
            user=self.member, seller__isnull=True, permission=self.perm_orders_view
        )
        self.assertEqual(row.effect, "allow")

    # 16. seller A override does not affect seller B
    def test_16_seller_a_does_not_affect_b(self):
        from saas.utils.apgs import apgs_has_permission

        set_user_permission(
            self.member, self.perm_orders_view, "allow", seller=self.vendor_a, actor=self.actor
        )
        # Seller A sees the allow
        self.assertTrue(apgs_has_permission(self.member, "orders_view", seller_id=self.vendor_a.id))
        # Seller B should NOT see it (no global override, no seller B override)
        self.assertFalse(apgs_has_permission(self.member, "orders_view", seller_id=self.vendor_b.id))

    # 17. seller override beats global (existing APGS semantics)
    def test_17_seller_beats_global(self):
        from saas.utils.apgs import apgs_has_permission

        # Global allow
        set_user_permission(self.member, self.perm_orders_view, "allow", seller=None, actor=self.actor)
        # Seller-specific deny
        set_user_permission(
            self.member, self.perm_orders_view, "deny", seller=self.vendor_a, actor=self.actor
        )
        # Seller A should see deny (seller-specific beats global)
        self.assertFalse(apgs_has_permission(self.member, "orders_view", seller_id=self.vendor_a.id))
        # But with no seller context, the global allow should still apply.
        # However, the user's seller is None (not vendor_a), so apgs_has_permission
        # with seller_id=None resolves to user.seller_id which is None -> s0.
        # The APGS query: Q(seller_id=0) | Q(seller__isnull=True) — global allow applies.
        self.assertTrue(apgs_has_permission(self.member, "orders_view", seller_id=None))

    # 18. reset seller override does not delete global override
    def test_18_reset_seller_preserves_global(self):
        from saas.utils.apgs import apgs_has_permission

        # Global allow
        set_user_permission(self.member, self.perm_orders_view, "allow", seller=None, actor=self.actor)
        # Seller-specific deny
        set_user_permission(
            self.member, self.perm_orders_view, "deny", seller=self.vendor_a, actor=self.actor
        )
        self.assertEqual(self._count_global_and_seller_overrides(), {"global": 1, "seller": 1})

        # Reset only seller-specific
        res = reset_user_permissions(
            self.member, ["orders_view"], seller=self.vendor_a, actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertEqual(res.removed, 1)

        # Global override must still be present
        self.assertEqual(
            UserPermissionOverride.objects.filter(
                user=self.member, seller__isnull=True, permission=self.perm_orders_view
            ).count(), 1
        )
        self.assertTrue(apgs_has_permission(self.member, "orders_view", seller_id=None))


# ---------------------------------------------------------------------------
# 19-22: Legacy compatibility
# ---------------------------------------------------------------------------
class LegacyCompatibilityTests(RbacWriteTestBase):
    """Tests 19-22: legacy fields remain untouched."""

    def test_19_permissions_json_unchanged(self):
        self.member.permissions_json = {"legacy_key": True, "another": False}
        self.member.save(update_fields=["permissions_json"])

        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.member.refresh_from_db()
        self.assertEqual(self.member.permissions_json, {"legacy_key": True, "another": False})

    def test_20_billing_role_fields_unchanged(self):
        self.member.billing_role_type = "supplier"
        self.member.billing_child_role = "sales_executive"
        self.member.save(update_fields=["billing_role_type", "billing_child_role"])

        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.member.refresh_from_db()
        self.assertEqual(self.member.billing_role_type, "supplier")
        self.assertEqual(self.member.billing_child_role, "sales_executive")

    def test_21_user_feature_override_unchanged(self):
        from billing.models import FeatureRegistry, UserFeatureOverride

        feature = FeatureRegistry.objects.first()
        self.assertIsNotNone(feature)
        UserFeatureOverride.objects.get_or_create(
            user=self.member, feature=feature, defaults={"is_enabled": True, "note": "manual"}
        )

        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.member.refresh_from_db()
        self.assertTrue(
            UserFeatureOverride.objects.filter(user=self.member, feature=feature).exists()
        )

    def test_22_legacy_bridge_tests_still_pass(self):
        """The existing BillingToAPGSSyncTests are in billing/tests.py.
        Here we verify sync_billing_role_to_apgs still works after our service."""
        from billing.hierarchy import sync_billing_role_to_apgs

        self.member.billing_role_type = "supplier"
        self.member.save(update_fields=["billing_role_type"])

        result = sync_billing_role_to_apgs(self.member)
        self.assertTrue(result.mapped)
        self.assertEqual(result.role_template_key, "supplier")

        graph = UserPermissionGraph.objects.get(id=result.user_permission_graph_id)
        self.assertEqual(graph.role.key, "supplier")


# ---------------------------------------------------------------------------
# 23-26: APGS correctness
# ---------------------------------------------------------------------------
class ApgsCorrectnessTests(RbacWriteTestBase):
    """Tests 23-26: effective state matches APGS resolver."""

    # 23. resulting effective state matches apgs_has_permission
    def test_23_effective_matches_apgs(self):
        from saas.utils.apgs import apgs_has_permission

        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "orders_view"))
        self.assertFalse(apgs_has_permission(self.member, "analytics_approve"))

        set_user_permission(self.member, self.perm_orders_view, "deny", actor=self.actor)
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

    # 24. reset correctly falls back to role
    def test_24_reset_falls_back_to_role(self):
        from saas.utils.apgs import apgs_has_permission

        # Deny the permission, then reset — role (customer) grants it.
        self.member.primary_role = "customer"
        self.member.save(update_fields=["primary_role"])

        set_user_permission(self.member, self.perm_orders_view, "deny", actor=self.actor)
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

        reset_user_permissions(self.member, ["orders_view"], actor=self.actor)
        # After reset, the role grant should restore the permission.
        self.assertTrue(apgs_has_permission(self.member, "orders_view"))

    # 25. explicit deny beats role allow
    def test_25_explicit_deny_beats_role(self):
        from saas.utils.apgs import apgs_has_permission

        self.member.primary_role = "customer"
        self.member.save(update_fields=["primary_role"])

        self.assertTrue(apgs_has_permission(self.member, "orders_view"))
        set_user_permission(self.member, self.perm_orders_view, "deny", actor=self.actor)
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

    # 26. explicit allow can override role absence
    def test_26_explicit_allow_overrides_role_absence(self):
        from saas.utils.apgs import apgs_has_permission

        self.member.primary_role = "customer"
        self.member.save(update_fields=["primary_role"])

        # analytics_approve is NOT granted by the customer role
        self.assertFalse(apgs_has_permission(self.member, "analytics_approve"))
        set_user_permission(self.member, self.perm_analytics_approve, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "analytics_approve"))


# ---------------------------------------------------------------------------
# 27-29: No override flooding
# ---------------------------------------------------------------------------
class NoOverrideFloodingTests(RbacWriteTestBase):
    """Tests 27-29: setting none / resetting / role assignment creates no NONE rows."""

    # 27. setting none creates zero override rows
    def test_27_none_creates_zero_rows(self):
        set_user_permission(self.member, self.perm_orders_view, "none", actor=self.actor)
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.member).count(), 0)

    # 28. resetting permissions does not create NONE rows
    def test_28_reset_no_none_rows(self):
        UserPermissionOverride.objects.create(
            user=self.member, permission=self.perm_orders_view,
            effect=UserPermissionOverride.EFFECT_ALLOW, note="prior",
        )
        reset_user_permissions(self.member, ["orders_view"], actor=self.actor)
        rows = UserPermissionOverride.objects.filter(user=self.member)
        self.assertEqual(rows.count(), 0)
        # No row should have effect NONE
        self.assertEqual(rows.filter(effect="none").count(), 0)

    # 29. normal role assignment does not seed 86 override rows
    def test_29_role_assignment_no_seed(self):
        role = RoleTemplate.objects.get(key="supplier", is_active=True)
        assign_role_template_to_user(self.member, role, actor=self.actor)
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.member).count(), 0)


# ---------------------------------------------------------------------------
# 30: Cache invalidation
# ---------------------------------------------------------------------------
class CacheInvalidationTests(RbacWriteTestBase):
    """Test 30: permission cache is invalidated after write.

    The APGS permset cache is keyed by **version tokens** --
    ``apgs:vg{vg}:vs{sv}:vu{uv}:permset:u<uid>:s<sid>:d<depth>`` -- read from
    ``saas.utils.apgs._get_version``.  A write bumps the relevant token(s) via
    ``rbac_service._invalidate_user_cache`` (which calls ``_bump_version``), so
    every affected key rotates and stale entries become unreachable.

    These tests resolve the *real* key with ``_build_cache_key`` and assert the
    version tokens bump, instead of the legacy literal
    ``apgs:permset:u<id>:s<sid>`` key -- which the version-token cache never
    stores, so ``cache.get(...)`` always returned ``None`` (the original cause
    of the four ``CacheInvalidationTests`` failures).
    """

    def test_30_cache_invalidated_after_write(self):
        """Grant becomes effective; later revoke invalidates the cache."""
        from saas.utils.apgs import _build_cache_key, _build_permset_for_user, _get_version, apgs_has_permission

        # No override yet -> denied.
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

        # Grant becomes effective.
        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "orders_view"))

        # Prime the versioned cache key -> a HIT on the real key format.
        _build_permset_for_user(self.member, seller_id=None)
        key = _build_cache_key(self.member.id, None, 0)
        self.assertIsNotNone(cache.get(key))
        vg0, vu0 = _get_version("global"), _get_version(f"u{self.member.id}")

        # Revoke -> version tokens bump, key rotates, fresh key MISSES (no stale
        # allow is served), and the revocation is effective on the next read.
        set_user_permission(self.member, self.perm_orders_view, "deny", actor=self.actor)
        self.assertTrue(
            _get_version("global") > vg0 or _get_version(f"u{self.member.id}") > vu0,
            "version tokens must bump on write",
        )
        self.assertNotEqual(key, _build_cache_key(self.member.id, None, 0))
        self.assertIsNone(cache.get(_build_cache_key(self.member.id, None, 0)))
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

    def test_30b_cache_invalidated_after_bulk(self):
        """Bulk seller-scoped writes invalidate only the affected seller's scope."""
        from vendors.models import Vendor
        from saas.utils.apgs import _build_cache_key, _build_permset_for_user, _get_version, apgs_has_permission

        # Vendor.owner is a OneToOneField, so the two sellers need distinct owners.
        vendor_a = Vendor.objects.create(owner=self.actor, name="Vendor A", subdomain="va-30b")
        vendor_b = Vendor.objects.create(owner=self.member, name="Vendor B", subdomain="vb-30b")

        # Give B a real allow we can prove survives an unrelated A-scoped write.
        bulk_set_user_permissions(self.member, ["orders_view"], "allow", seller=vendor_b, actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "orders_view", seller_id=vendor_b.id))

        # Prime both seller-scope caches.
        _build_permset_for_user(self.member, seller_id=vendor_a.id)
        _build_permset_for_user(self.member, seller_id=vendor_b.id)
        key_a = _build_cache_key(self.member.id, vendor_a.id, 0)
        key_b = _build_cache_key(self.member.id, vendor_b.id, 0)
        self.assertIsNotNone(cache.get(key_a))
        self.assertIsNotNone(cache.get(key_b))
        vs_b_before = _get_version(f"s{vendor_b.id}")

        # Unrelated bulk grant scoped to seller A only.
        bulk_set_user_permissions(self.member, ["billing_view"], "allow", seller=vendor_a, actor=self.actor)

        # Seller B's scope token was NOT bumped by a seller-A write.
        self.assertEqual(_get_version(f"s{vendor_b.id}"), vs_b_before)
        # Seller A's scope token rotated -> its versioned key is a fresh MISS.
        self.assertNotEqual(key_a, _build_cache_key(self.member.id, vendor_a.id, 0))
        self.assertIsNone(cache.get(_build_cache_key(self.member.id, vendor_a.id, 0)))
        # Seller B's allow survives (no cross-seller stale allow / no revocation).
        self.assertTrue(apgs_has_permission(self.member, "orders_view", seller_id=vendor_b.id))
        # Seller A's new grant is effective.
        self.assertTrue(apgs_has_permission(self.member, "billing_view", seller_id=vendor_a.id))

    def test_30c_cache_invalidated_after_reset(self):
        """Resetting a permission revokes it immediately and invalidates the cache."""
        from saas.utils.apgs import _build_cache_key, _build_permset_for_user, _get_version, apgs_has_permission

        # Grant, then confirm it is effective.
        set_user_permission(self.member, self.perm_orders_view, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "orders_view"))

        _build_permset_for_user(self.member, seller_id=None)
        key = _build_cache_key(self.member.id, None, 0)
        self.assertIsNotNone(cache.get(key))
        vg0, vu0 = _get_version("global"), _get_version(f"u{self.member.id}")

        # Reset deletes the override row and bumps the version tokens.
        reset_user_permissions(self.member, ["orders_view"], actor=self.actor)

        # Version tokens bumped -> key rotated -> fresh key MISSES (before rebuild).
        self.assertTrue(
            _get_version("global") > vg0 or _get_version(f"u{self.member.id}") > vu0,
            "version tokens must bump on reset",
        )
        self.assertNotEqual(key, _build_cache_key(self.member.id, None, 0))
        self.assertIsNone(cache.get(_build_cache_key(self.member.id, None, 0)))

        # Revocation is effective immediately (rebuild reads the live DB).
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))

    def test_30d_cache_owner_inheritance_invalidated(self):
        """An owner's permission change invalidates inheriting children (no stale allow).

        Member inherits from actor via ``inherit_from_owner=True``. A change to the
        owner's permission bumps the GLOBAL (and the child's user) token, which
        rotates the child's cache key, so the child's next read rebuilds and
        cannot serve a stale allow.
        """
        from saas.utils.apgs import _build_cache_key, _build_permset_for_user, _get_version, apgs_has_permission

        # member.parent is already actor (set in setUp); add an inheriting graph.
        role = RoleTemplate.objects.get(key="customer", is_active=True)
        UserPermissionGraph.objects.create(
            user=self.member, role=role, seller=None,
            inherit_from_owner=True, is_active=True,
        )

        # Owner holds an allow for orders_view -> member inherits it (effective).
        set_user_permission(self.actor, self.perm_orders_view, "allow", actor=self.actor)
        self.assertTrue(apgs_has_permission(self.member, "orders_view"))

        # Prime both caches: child at depth 0; owner rebuilt at depth 1 by child.
        _build_permset_for_user(self.member, seller_id=None)
        member_key = _build_cache_key(self.member.id, None, 0)
        owner_key = _build_cache_key(self.actor.id, None, 1)
        self.assertIsNotNone(cache.get(member_key))
        self.assertIsNotNone(cache.get(owner_key))
        vg0 = _get_version("global")

        # Revoke on the owner -> deny propagates to the inheriting child.
        set_user_permission(self.actor, self.perm_orders_view, "deny", actor=self.actor)

        # Global token bumped (owner change reaches the inheriting child).
        self.assertGreater(_get_version("global"), vg0)
        # Both versioned keys rotated and now MISS (no stale allow can be served).
        self.assertNotEqual(member_key, _build_cache_key(self.member.id, None, 0))
        self.assertIsNone(cache.get(_build_cache_key(self.member.id, None, 0)))
        self.assertNotEqual(owner_key, _build_cache_key(self.actor.id, None, 1))
        self.assertIsNone(cache.get(_build_cache_key(self.actor.id, None, 1)))

        # Revocation is effective for the child too (inherited deny wins).
        self.assertFalse(apgs_has_permission(self.member, "orders_view"))


# ---------------------------------------------------------------------------
# 31-32: Authorization
# ---------------------------------------------------------------------------
class AuthorizationTests(RbacWriteTestBase):
    """Tests 31-32: unauthorized actor rejected, authorized actor succeeds."""

    def test_31_unauthorized_actor_rejected(self):
        from django.core.exceptions import PermissionDenied

        unauthorized = User.objects.create_user(
            email="unauthorized@example.com",
            password="pass12345",
            username="unauth",
            mobile="9990005001",
        )
        with self.assertRaises(PermissionDenied):
            set_user_permission(self.member, self.perm_orders_view, "allow", actor=unauthorized)

    def test_31b_unauthorized_actor_rejected_bulk(self):
        from django.core.exceptions import PermissionDenied

        unauthorized = User.objects.create_user(
            email="unauthorized2@example.com",
            password="pass12345",
            username="unauth2",
            mobile="9990005002",
        )
        with self.assertRaises(PermissionDenied):
            bulk_set_user_permissions(
                self.member, ["orders_view"], "allow", actor=unauthorized
            )

    def test_31c_unauthorized_actor_rejected_reset(self):
        from django.core.exceptions import PermissionDenied

        unauthorized = User.objects.create_user(
            email="unauthorized3@example.com",
            password="pass12345",
            username="unauth3",
            mobile="9990005003",
        )
        with self.assertRaises(PermissionDenied):
            reset_user_permissions(self.member, ["orders_view"], actor=unauthorized)

    def test_31d_unauthorized_actor_rejected_role(self):
        from django.core.exceptions import PermissionDenied

        unauthorized = User.objects.create_user(
            email="unauthorized4@example.com",
            password="pass12345",
            username="unauth4",
            mobile="9990005004",
        )
        with self.assertRaises(PermissionDenied):
            assign_role_template_to_user(self.member, "supplier", actor=unauthorized)

    def test_31e_none_actor_rejected(self):
        from django.core.exceptions import PermissionDenied

        with self.assertRaises(PermissionDenied):
            set_user_permission(self.member, self.perm_orders_view, "allow", actor=None)

    # 32. authorized actor succeeds
    def test_32_authorized_actor_succeeds(self):
        res = set_user_permission(
            self.member, self.perm_orders_view, "allow", actor=self.actor
        )
        self.assertTrue(res.success)
        self.assertTrue(res.changed)

        res_bulk = bulk_set_user_permissions(
            self.member, ["billing_view"], "allow", actor=self.actor
        )
        self.assertTrue(res_bulk.success)

        res_reset = reset_user_permissions(
            self.member, ["billing_view"], actor=self.actor
        )
        self.assertTrue(res_reset.success)

        res_role = assign_role_template_to_user(
            self.member, "supplier", actor=self.actor
        )
        self.assertTrue(res_role.success)
