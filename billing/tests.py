from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone

from billing.models import FeatureRegistry, Plan, PlanFeature, Subscription
from billing.services import get_effective_plan, user_has_feature
from django.contrib.auth import get_user_model
from khataapp.models import UserProfile


class GroupPlanPermissionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="user1@example.com",
            password="pass12345",
            username="user1",
            mobile="9990001111",
        )
        UserProfile.objects.create(user=self.user)

        self.group_basic = Group.objects.create(name="basic-group")
        self.group_pro = Group.objects.create(name="pro-group")

        self.plan_basic = Plan.objects.create(name="Basic", price=0, price_monthly=0, price_yearly=0, trial_days=0, active=True)
        self.plan_pro = Plan.objects.create(name="Pro", price=999, price_monthly=999, price_yearly=9999, trial_days=0, active=True)

        self.plan_basic.groups.add(self.group_basic)
        self.plan_pro.groups.add(self.group_pro)

    def test_effective_plan_from_group_when_no_subscription_or_profile_plan(self):
        profile = self.user.khata_profile
        profile.plan = None
        profile.save(update_fields=["plan"])

        self.user.groups.add(self.group_pro)

        plan = get_effective_plan(self.user)
        self.assertIsNotNone(plan)
        self.assertEqual(plan.id, self.plan_pro.id)

    def test_effective_plan_prefers_active_subscription(self):
        self.user.groups.add(self.group_pro)

        Subscription.objects.create(user=self.user, plan=self.plan_basic, status="active", start_date=timezone.now())

        plan = get_effective_plan(self.user)
        self.assertIsNotNone(plan)
        self.assertEqual(plan.id, self.plan_basic.id)

    def test_user_has_feature_uses_group_plan(self):
        profile = self.user.khata_profile
        profile.plan = None
        profile.save(update_fields=["plan"])
        self.user.groups.add(self.group_pro)

        feature = FeatureRegistry.objects.create(key="custom.group_feature", label="Group Feature", group="Test", active=True)
        PlanFeature.objects.create(plan=self.plan_pro, feature=feature, enabled=True)

        self.assertTrue(user_has_feature(self.user, "custom.group_feature"))


class BillingToAPGSSyncTests(TestCase):
    """
    Tests for the billing -> APGS compatibility bridge (sync_billing_role_to_apgs).
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Seed enterprise control RoleTemplates in the test database
        from enterprise_control.management.commands.seed_enterprise_control import Command as SeedCommand
        SeedCommand().handle()

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="pass12345",
            username="owner",
            mobile="9990000000",
        )
        UserProfile.objects.create(user=self.owner)

    def _create_member(self, role_type: str, child_role: str = "", email_suffix: str = "member") -> "User":
        User = get_user_model()
        # Generate unique mobile using a counter to avoid uniqueness conflicts
        import time
        unique_suffix = str(int(time.time() * 1000) % 1000000).zfill(6)
        user = User.objects.create_user(
            email=f"{email_suffix}@example.com",
            password="pass12345",
            username=f"{email_suffix}_{role_type}",
            mobile=f"999{unique_suffix}",
        )
        user.parent = self.owner
        user.billing_role_type = role_type
        user.billing_child_role = child_role
        user.save()
        return user

    def test_supplier_maps_to_apgs_supplier(self):
        """A. supplier user -> APGS supplier RoleTemplate"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph, RoleTemplate

        user = self._create_member("supplier", "sales_executive")
        result = sync_billing_role_to_apgs(user)

        self.assertTrue(result.mapped)
        self.assertEqual(result.role_template_key, "supplier")
        self.assertIsNotNone(result.user_permission_graph_id)

        graph = UserPermissionGraph.objects.get(id=result.user_permission_graph_id)
        self.assertEqual(graph.role.key, "supplier")
        self.assertEqual(graph.user_id, user.id)
        self.assertTrue(graph.is_active)

    def test_vendor_maps_to_apgs_ecommerce_vendor(self):
        """B. vendor user -> APGS ecommerce_vendor RoleTemplate"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph, RoleTemplate

        user = self._create_member("vendor", "shop_manager")
        result = sync_billing_role_to_apgs(user)

        self.assertTrue(result.mapped)
        self.assertEqual(result.role_template_key, "ecommerce_vendor")
        self.assertIsNotNone(result.user_permission_graph_id)

        graph = UserPermissionGraph.objects.get(id=result.user_permission_graph_id)
        self.assertEqual(graph.role.key, "ecommerce_vendor")

    def test_customer_maps_to_apgs_customer(self):
        """C. customer user -> APGS customer RoleTemplate"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        user = self._create_member("customer", "family_member")
        result = sync_billing_role_to_apgs(user)

        self.assertTrue(result.mapped)
        self.assertEqual(result.role_template_key, "customer")
        self.assertIsNotNone(result.user_permission_graph_id)

        graph = UserPermissionGraph.objects.get(id=result.user_permission_graph_id)
        self.assertEqual(graph.role.key, "customer")

    def test_field_agent_maps_to_apgs_agent(self):
        """D. field_agent user -> APGS agent RoleTemplate"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        user = self._create_member("field_agent", "field_executive")
        result = sync_billing_role_to_apgs(user)

        self.assertTrue(result.mapped)
        self.assertEqual(result.role_template_key, "agent")
        self.assertIsNotNone(result.user_permission_graph_id)

        graph = UserPermissionGraph.objects.get(id=result.user_permission_graph_id)
        self.assertEqual(graph.role.key, "agent")

    def test_ai_agent_remains_unmapped(self):
        """E. ai_agent remains unmapped"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        user = self._create_member("ai_agent", "chatbot_agent")
        result = sync_billing_role_to_apgs(user)

        self.assertFalse(result.mapped)
        self.assertIsNone(result.role_template_key)
        self.assertIsNone(result.user_permission_graph_id)
        self.assertIn("unmapped", result.message)

        # No UserPermissionGraph should be created
        self.assertFalse(UserPermissionGraph.objects.filter(user=user).exists())

    def test_unknown_role_remains_safe(self):
        """F. unknown/unmapped role remains safe"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        user = self._create_member("unknown_role")
        result = sync_billing_role_to_apgs(user)

        self.assertFalse(result.mapped)
        self.assertIsNone(result.user_permission_graph_id)
        self.assertIn("unmapped", result.message)

        self.assertFalse(UserPermissionGraph.objects.filter(user=user).exists())

    def test_permissions_json_preserved(self):
        """G. existing permissions_json is preserved"""
        from billing.hierarchy import sync_billing_role_to_apgs, apply_billing_defaults_to_user

        user = self._create_member("supplier")
        user.permissions_json = {"custom_key": True, "another_key": False}
        user.save()

        apply_billing_defaults_to_user(user, overwrite=False)
        sync_billing_role_to_apgs(user)

        user.refresh_from_db()
        self.assertTrue(user.permissions_json.get("custom_key"))
        self.assertFalse(user.permissions_json.get("another_key"))

    def test_user_permission_override_preserved(self):
        """H. existing UserPermissionOverride rows are preserved"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionOverride, PermissionNode, UserPermissionGraph

        user = self._create_member("supplier")
        # Create a PermissionNode and an override for it
        perm = PermissionNode.objects.create(key="custom_perm", label="Custom", module="test", is_active=True)
        override = UserPermissionOverride.objects.create(
            user=user, permission=perm, effect=UserPermissionOverride.EFFECT_ALLOW, note="manual"
        )

        sync_billing_role_to_apgs(user)

        user.refresh_from_db()
        override.refresh_from_db()
        self.assertEqual(override.effect, UserPermissionOverride.EFFECT_ALLOW)
        self.assertEqual(override.note, "manual")

    def test_edit_user_updates_apgs_role_when_mapping_changes(self):
        """I. editing an existing user updates the APGS role when mapping changes"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        user = self._create_member("customer")
        result1 = sync_billing_role_to_apgs(user)
        self.assertEqual(result1.role_template_key, "customer")

        # Change role to supplier
        user.billing_role_type = "supplier"
        user.save()
        result2 = sync_billing_role_to_apgs(user, overwrite=True)
        self.assertEqual(result2.role_template_key, "supplier")

        # Same graph should be updated, not duplicated
        graphs = UserPermissionGraph.objects.filter(user=user)
        self.assertEqual(graphs.count(), 1)
        self.assertEqual(graphs.first().role.key, "supplier")

    def test_no_duplicate_user_permission_graph_rows(self):
        """J. no duplicate UserPermissionGraph rows are created"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        user = self._create_member("supplier")
        sync_billing_role_to_apgs(user)
        sync_billing_role_to_apgs(user)
        sync_billing_role_to_apgs(user, overwrite=True)

        self.assertEqual(UserPermissionGraph.objects.filter(user=user).count(), 1)

    def test_sub_user_remains_unmapped(self):
        """sub_user with child roles should remain unmapped (no reliable mapping)"""
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph

        for i, child in enumerate(["team_member", "operator", "data_entry", "viewer", "support_staff"]):
            user = self._create_member("sub_user", child, email_suffix=f"sub_{child}_{i}")
            result = sync_billing_role_to_apgs(user)
            self.assertFalse(result.mapped, f"sub_user/{child} should not map")
            self.assertFalse(UserPermissionGraph.objects.filter(user=user).exists())

    def test_sync_returns_useful_result_for_logging(self):
        """SyncResult should contain useful fields for logging/tests"""
        from billing.hierarchy import sync_billing_role_to_apgs, SyncResult

        user = self._create_member("vendor")
        result = sync_billing_role_to_apgs(user)

        self.assertIsInstance(result, SyncResult)
        self.assertTrue(result.mapped)
        self.assertEqual(result.role_template_key, "ecommerce_vendor")
        self.assertIsInstance(result.user_permission_graph_id, int)
        self.assertIsInstance(result.message, str)
        self.assertIn("synced", result.message)

    def test_sync_with_none_user_returns_safe_result(self):
        """sync_billing_role_to_apgs handles None user gracefully"""
        from billing.hierarchy import sync_billing_role_to_apgs

        result = sync_billing_role_to_apgs(None)
        self.assertFalse(result.mapped)
        self.assertIsNone(result.user_permission_graph_id)
        self.assertEqual(result.message, "user is None")

    def test_sync_with_empty_role_type_returns_safe_result(self):
        """sync_billing_role_to_apgs handles empty billing_role_type gracefully"""
        from billing.hierarchy import sync_billing_role_to_apgs

        User = get_user_model()
        user = User.objects.create_user(
            email="empty_role@example.com",
            password="pass12345",
            username="empty_role",
            mobile="9990009999",
        )
        user.billing_role_type = ""
        user.save()

        result = sync_billing_role_to_apgs(user)
        self.assertFalse(result.mapped)
        self.assertEqual(result.message, "billing_role_type is empty")

    def test_sync_invalidates_versioned_cache(self):
        """sync_billing_role_to_apgs must bump the APGS version-token cache.

        Regression for billing/hierarchy.py: it previously deleted the legacy
        literal key 'apgs:permset:u<id>:s<sid>', which the version-token cache
        (saas.utils.apgs._build_cache_key) no longer stores, so a role promotion
        via the sync bridge left a stale permset cached and a later
        apgs_has_permission() returned the OLD role's grants. It now routes
        through rbac_service._invalidate_user_cache.
        """
        from django.core.cache import cache
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.utils.apgs import (
            _build_cache_key,
            _build_permset_for_user,
            _get_version,
            apgs_has_permission,
        )

        member = self._create_member("supplier", "sales_executive")
        sync_billing_role_to_apgs(member)  # supplier graph grants orders_view
        self.assertTrue(apgs_has_permission(member, "orders_view"))

        # Prime the versioned permset cache for the global seller scope.
        _build_permset_for_user(member, seller_id=0)
        key = _build_cache_key(member.id, 0, 0)
        self.assertIsNotNone(cache.get(key))
        vg0 = _get_version("global")

        # Promote supplier -> field_agent (-> 'agent' RoleTemplate, which does NOT grant orders_view).
        member.billing_role_type = "field_agent"
        member.billing_child_role = "field_executive"
        member.save(update_fields=["billing_role_type", "billing_child_role"])
        sync_billing_role_to_apgs(member, overwrite=True)

        # Version token bumped -> key rotated -> fresh key MISSES.
        self.assertGreater(_get_version("global"), vg0)
        self.assertNotEqual(key, _build_cache_key(member.id, 0, 0))
        self.assertIsNone(cache.get(_build_cache_key(member.id, 0, 0)))

        # Promotion is effective on the production auth path: orders_view is no
        # longer granted -- no stale allow survives the role change.
        self.assertFalse(apgs_has_permission(member, "orders_view"))


class BillingAPGSReadOnlyMatrixTests(TestCase):
    """
    STEP 2A: read-only APGS permission matrix surfaced on the Billing user edit
    Access tab. These tests assert the matrix is derived from live state only
    (no graph/override writes) and agrees with apgs_has_permission().
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import Command as SeedCommand
        SeedCommand().handle()  # idempotent (update_or_create)

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="matrix@example.com",
            password="pass12345",
            username="matrix_user",
            mobile="9990002222",
        )

    def _row_by_key(self, matrix, key):
        for r in matrix["rows"]:
            if r["key"] == key:
                return r
        return None

    # A) one row per active PermissionNode
    def test_a_one_row_per_active_node(self):
        from saas.models import PermissionNode
        from saas.utils.registry import build_permission_matrix_for_user
        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(matrix["counters"]["total"], PermissionNode.objects.filter(is_active=True).count())
        self.assertEqual(len(matrix["rows"]), PermissionNode.objects.filter(is_active=True).count())

    # B) counters are internally consistent with the row set
    def test_b_counters_consistent_with_rows(self):
        from saas.utils.registry import build_permission_matrix_for_user
        matrix = build_permission_matrix_for_user(self.user)
        rows = matrix["rows"]
        self.assertEqual(matrix["counters"]["total"], len(rows))
        self.assertEqual(matrix["counters"]["role_granted"], sum(1 for r in rows if r["role_granted"]))
        self.assertEqual(matrix["counters"]["explicit_allow"], sum(1 for r in rows if r["override_effect"] == "allow"))
        self.assertEqual(matrix["counters"]["explicit_deny"], sum(1 for r in rows if r["override_effect"] == "deny"))
        self.assertEqual(matrix["counters"]["effective"], sum(1 for r in rows if r["effective"]))

    # C) no authenticated user -> empty matrix, no raise, no DB writes
    def test_c_no_user_all_effective_off(self):
        from saas.models import UserPermissionGraph, UserPermissionOverride
        from saas.utils.registry import build_permission_matrix_for_user
        before = {
            "graphs": UserPermissionGraph.objects.count(),
            "overrides": UserPermissionOverride.objects.count(),
        }
        matrix = build_permission_matrix_for_user(None)
        after = {
            "graphs": UserPermissionGraph.objects.count(),
            "overrides": UserPermissionOverride.objects.count(),
        }
        self.assertEqual(before, after)
        self.assertEqual(matrix["counters"]["total"], 0)
        self.assertEqual(matrix["counters"]["effective"], 0)
        self.assertEqual(matrix["counters"]["role_granted"], 0)
        self.assertEqual(matrix["rows"], [])
        self.assertEqual(matrix["by_module"], [])

    # D) unauthenticated (anonymous) user is handled safely, no writes
    def test_d_anonymous_user_safe(self):
        from django.contrib.auth.models import AnonymousUser
        from saas.models import UserPermissionGraph, UserPermissionOverride
        from saas.utils.registry import build_permission_matrix_for_user
        before = {
            "graphs": UserPermissionGraph.objects.count(),
            "overrides": UserPermissionOverride.objects.count(),
        }
        matrix = build_permission_matrix_for_user(AnonymousUser())
        after = {
            "graphs": UserPermissionGraph.objects.count(),
            "overrides": UserPermissionOverride.objects.count(),
        }
        self.assertEqual(before, after)
        self.assertEqual(matrix["counters"]["total"], 0)
        self.assertEqual(matrix["counters"]["effective"], 0)
        self.assertEqual(matrix["rows"], [])

    # E) superuser -> owner_bypass -> every node effective, matches apgs_has_permission
    def test_e_superuser_all_effective(self):
        from saas.utils.apgs import apgs_has_permission
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.is_superuser = True
        self.user.is_staff = True
        self.user.save(update_fields=["is_superuser", "is_staff"])
        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(matrix["counters"]["effective"], matrix["counters"]["total"])
        self.assertEqual(matrix["counters"]["effective"], 86)
        for r in matrix["rows"]:
            self.assertTrue(apgs_has_permission(self.user, r["key"]), msg=r["key"])

    # F) plain authenticated user with no role -> all off
    def test_f_normal_user_without_roles_all_off(self):
        from saas.utils.registry import build_permission_matrix_for_user
        self.assertTrue(self.user.is_authenticated)
        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(matrix["counters"]["effective"], 0)
        self.assertEqual(matrix["counters"]["role_granted"], 0)
        self.assertTrue(all(not r["effective"] for r in matrix["rows"]))

    # G) primary_role=customer grants the customer subset and matches apgs_has_permission exactly
    def test_g_customer_role_grants_subset(self):
        from saas.utils.apgs import apgs_has_permission
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.primary_role = "customer"  # instance attr (not a DB field)
        matrix = build_permission_matrix_for_user(self.user)
        customer_keys = {"web_access", "app_access", "billing_view", "orders_view"}
        for r in matrix["rows"]:
            expected = apgs_has_permission(self.user, r["key"])
            self.assertEqual(r["effective"], expected, msg=r["key"])
        self.assertEqual(matrix["counters"]["role_granted"], len(customer_keys))
        for k in customer_keys:
            self.assertTrue(self._row_by_key(matrix, k)["effective"], msg=k)
        self.assertEqual(matrix["counters"]["effective"], len(customer_keys))

    # H) role_source label reflects the granting RoleTemplate label
    def test_h_role_source_label(self):
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.primary_role = "customer"
        matrix = build_permission_matrix_for_user(self.user)
        row = self._row_by_key(matrix, "orders_view")
        self.assertTrue(row["role_granted"])
        self.assertEqual(row["role_effect"], "allow")
        self.assertEqual(row["role_source"], "Customer")

    # I) explicit override DENY beats an allow role edge
    def test_i_override_deny_wins_over_role_allow(self):
        from saas.models import PermissionNode, UserPermissionOverride
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.primary_role = "customer"
        perm = PermissionNode.objects.get(key="orders_view")
        UserPermissionOverride.objects.create(user=self.user, permission=perm, effect=UserPermissionOverride.EFFECT_DENY)
        matrix = build_permission_matrix_for_user(self.user)
        row = self._row_by_key(matrix, "orders_view")
        self.assertFalse(row["effective"])
        self.assertEqual(row["override_effect"], "deny")
        self.assertEqual(matrix["counters"]["explicit_deny"], 1)

    # J) explicit override ALLOW grants a node the role would not
    def test_j_override_allow_grants_when_role_does_not(self):
        from saas.models import PermissionNode, UserPermissionOverride
        from saas.utils.registry import build_permission_matrix_for_user
        from enterprise_control.rbac_service import _invalidate_user_cache
        self.user.primary_role = "customer"
        perm = PermissionNode.objects.get(key="analytics_approve")
        UserPermissionOverride.objects.create(user=self.user, permission=perm, effect=UserPermissionOverride.EFFECT_ALLOW)
        _invalidate_user_cache(self.user.id)
        matrix = build_permission_matrix_for_user(self.user)
        row = self._row_by_key(matrix, "analytics_approve")
        self.assertTrue(row["effective"])
        self.assertEqual(row["override_effect"], "allow")
        self.assertEqual(matrix["counters"]["explicit_allow"], 1)

    # K) role_effect surfaces "deny" when a deny edge exists for a node.
    # NOTE: RoleTemplatePermission has unique_together(role, permission), so
    # the seed already creates an ALLOW edge for (customer, billing_view).
    # We instead flip the existing edge to DENY (update) so the deny effect is
    # observable without violating the constraint.
    def test_k_role_deny_effect_displayed(self):
        from saas.models import PermissionNode, RoleTemplate, RoleTemplatePermission
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.primary_role = "customer"
        cust_role = RoleTemplate.objects.get(key="customer", is_active=True)
        perm = PermissionNode.objects.get(key="billing_view")
        edge = RoleTemplatePermission.objects.get(role=cust_role, permission=perm)
        edge.effect = RoleTemplatePermission.EFFECT_DENY
        edge.save(update_fields=["effect"])
        matrix = build_permission_matrix_for_user(self.user)
        row = self._row_by_key(matrix, "billing_view")
        self.assertFalse(row["effective"])
        self.assertEqual(row["role_effect"], "deny")
        self.assertEqual(row["role_granted"], False)

    # L) by_module partitions every row exactly once, in module order
    def test_l_by_module_partition(self):
        from saas.utils.registry import build_permission_matrix_for_user
        matrix = build_permission_matrix_for_user(self.user)
        total = sum(len(g["rows"]) for g in matrix["by_module"])
        self.assertEqual(total, len(matrix["rows"]))
        seen_keys = [r["key"] for g in matrix["by_module"] for r in g["rows"]]
        self.assertEqual(sorted(seen_keys), sorted(r["key"] for r in matrix["rows"]))

    # M) read-only guarantee: helper performs no DB writes
    def test_m_helper_writes_nothing(self):
        from saas.models import UserPermissionGraph, UserPermissionOverride
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.primary_role = "customer"
        before = {
            "graphs": UserPermissionGraph.objects.count(),
            "overrides": UserPermissionOverride.objects.count(),
        }
        for _ in range(3):
            build_permission_matrix_for_user(self.user)
        after = {
            "graphs": UserPermissionGraph.objects.count(),
            "overrides": UserPermissionOverride.objects.count(),
        }
        self.assertEqual(before, after)

    # N) view helper returns a well-formed dict and never raises.
    # Invalid input (None / AnonymousUser / garbage) yields an empty matrix
    # so the Access tab never renders junk -- but a real authenticated user
    # still produces the full 86-row universe.
    def test_n_view_helper_shape_safe(self):
        from billing.views import _apgs_matrix_for
        matrix = _apgs_matrix_for(self.user)
        for k in ("rows", "by_module", "counters"):
            self.assertIn(k, matrix)
        for c in ("total", "role_granted", "explicit_allow", "explicit_deny", "effective"):
            self.assertIn(c, matrix["counters"])
        self.assertEqual(matrix["counters"]["total"], 86)
        # A broken user must not blow up the Access tab.
        bad = _apgs_matrix_for(object())
        self.assertEqual(bad["counters"]["total"], 0)
        self.assertEqual(bad["rows"], [])
        self.assertEqual(bad["by_module"], [])
        none_matrix = _apgs_matrix_for(None)
        self.assertEqual(none_matrix["counters"]["total"], 0)

    # O) template carries the Step 2A read-only card markers.
    # The template lives at billing/templates/billing/user_form.html which is
    # served via APP_DIRS; locate it on disk (DIRS or app template dir). Read
    # with utf-8 explicitly -- the template contains non-ASCII glyphs (em dash,
    # etc.) that the default locale encoding cannot decode.
    def test_o_template_has_readonly_card(self):
        from pathlib import Path
        from django.conf import settings
        source = None
        candidates = []
        for d in settings.TEMPLATES:
            for base in d.get("DIRS", []):
                candidates.append(Path(base) / "billing" / "user_form.html")
            if d.get("APP_DIRS"):
                import billing
                app_dir = Path(billing.__file__).resolve().parent / "templates"
                candidates.append(app_dir / "billing" / "user_form.html")
        for p in candidates:
            if p.exists():
                source = p.read_text(encoding="utf-8")
                break
        self.assertIsNotNone(source, f"billing/user_form.html not found; tried {candidates}")
        self.assertIn("Enterprise RBAC", source)
        self.assertIn("READ ONLY", source)
        self.assertIn("Step 2A", source)
        self.assertIn("{{ apgs_matrix.counters.total }}", source)
        # The legacy Access Matrix and PRESETS block must remain in place.
        self.assertIn("Access Matrix (Full List)", source)
        self.assertIn("{% for p in permission_toggles %}", source)
        self.assertIn("{% for f in feature_rows %}", source)
        self.assertIn("{% for p in quick_presets %}", source)
        self.assertIn('id="apgsSearch"', source)


class BillingAPGSMatrixRoleMappingTests(TestCase):
    """
    STEP 2A (matrix level): the read-only matrix must resolve the mapped APGS
    roles a Billing user is entitled to (via an active UserPermissionGraph),
    must NOT invent a role for unmapped Billing roles, must respect seller vs
    global scope, must represent owner inheritance, and must stay read-only
    for the whole billing user edit page render.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import Command as SeedCommand
        SeedCommand().handle()  # idempotent (update_or_create)

    def setUp(self):
        # The APGS permset resolver memoises for 30s under
        # "apgs:permset:u<id>:s<seller>". Clear it so each test starts from
        # live DB state (the matrix helper only invalidates its own target key).
        from django.core.cache import cache
        cache.clear()
        User = get_user_model()
        self.owner = User.objects.create_user(
            email="matrix_owner@example.com",
            password="pass12345",
            username="matrix_owner",
            mobile="9980001111",
        )
        self.user = User.objects.create_user(
            email="matrix_role@example.com",
            password="pass12345",
            username="matrix_role_user",
            mobile="9980002222",
        )
        self.user.parent = self.owner
        self.user.save(update_fields=["parent"])
        # The billing user edit page is owner-gated; make the owner a manager.
        self.owner.is_staff = True
        self.owner.save(update_fields=["is_staff"])

    def _row_by_key(self, matrix, key):
        for r in matrix["rows"]:
            if r["key"] == key:
                return r
        return None

    def _grant_graph(self, role_key, *, seller=None, inherit=True):
        from saas.models import RoleTemplate, UserPermissionGraph
        role = RoleTemplate.objects.get(key=role_key, is_active=True)
        return UserPermissionGraph.objects.create(
            user=self.user, role=role, seller=seller, inherit_from_owner=inherit, is_active=True
        )

    # D) supplier resolves the APGS `supplier` RoleTemplate and shows its label
    def test_d_supplier_graph_resolves_supplier_role(self):
        from saas.utils.apgs import apgs_has_permission
        from saas.utils.registry import build_permission_matrix_for_user
        self._grant_graph("supplier")
        matrix = build_permission_matrix_for_user(self.user)
        row = self._row_by_key(matrix, "suppliers_view")
        self.assertIsNotNone(row)
        self.assertTrue(row["role_granted"])
        self.assertEqual(row["role_effect"], "allow")
        self.assertEqual(row["role_source"], "Supplier")
        self.assertTrue(row["effective"])
        self.assertTrue(apgs_has_permission(self.user, "suppliers_view"))

    # E) vendor resolves the APGS `ecommerce_vendor` RoleTemplate
    def test_e_vendor_graph_resolves_ecommerce_vendor(self):
        from saas.utils.registry import build_permission_matrix_for_user
        self._grant_graph("ecommerce_vendor")
        matrix = build_permission_matrix_for_user(self.user)
        row = self._row_by_key(matrix, "ecommerce_view")
        self.assertIsNotNone(row)
        self.assertTrue(row["role_granted"])
        self.assertEqual(row["role_source"], "Ecommerce Vendor")
        # A vendor must not silently gain the customer-only portal grants.
        self.assertFalse(self._row_by_key(matrix, "billing_view")["role_granted"])

    # F) customer resolves the APGS `customer` RoleTemplate
    def test_f_customer_graph_resolves_customer(self):
        from saas.utils.registry import build_permission_matrix_for_user
        self._grant_graph("customer")
        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(self._row_by_key(matrix, "orders_view")["role_source"], "Customer")
        self.assertTrue(self._row_by_key(matrix, "orders_view")["effective"])
        self.assertFalse(self._row_by_key(matrix, "analytics_view")["role_granted"])

    # G) field_agent resolves the APGS `agent` RoleTemplate
    def test_g_field_agent_graph_resolves_agent(self):
        from saas.utils.registry import build_permission_matrix_for_user
        self._grant_graph("agent")
        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(self._row_by_key(matrix, "crm_view")["role_source"], "Agent")
        self.assertTrue(self._row_by_key(matrix, "crm_view")["effective"])
        self.assertFalse(self._row_by_key(matrix, "suppliers_view")["role_granted"])

    # H) sub_user: no APGS role is invented by the matrix
    def test_h_sub_user_invents_no_role(self):
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.billing_role_type = "sub_user"
        self.user.billing_child_role = "operator"
        self.user.save(update_fields=["billing_role_type", "billing_child_role"])

        result = sync_billing_role_to_apgs(self.user)
        self.assertFalse(result.mapped)
        self.assertFalse(UserPermissionGraph.objects.filter(user=self.user).exists())

        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(matrix["counters"]["total"], 86)
        self.assertEqual(matrix["counters"]["role_granted"], 0)
        self.assertEqual(matrix["counters"]["effective"], 0)
        self.assertTrue(all(r["role_source"] == "" for r in matrix["rows"]))

    # I) ai_agent: no APGS role is invented by the matrix
    def test_i_ai_agent_invents_no_role(self):
        from billing.hierarchy import sync_billing_role_to_apgs
        from saas.models import UserPermissionGraph
        from saas.utils.registry import build_permission_matrix_for_user
        self.user.billing_role_type = "ai_agent"
        self.user.billing_child_role = "chatbot_agent"
        self.user.save(update_fields=["billing_role_type", "billing_child_role"])

        result = sync_billing_role_to_apgs(self.user)
        self.assertFalse(result.mapped)
        self.assertFalse(UserPermissionGraph.objects.filter(user=self.user).exists())

        matrix = build_permission_matrix_for_user(self.user)
        self.assertEqual(matrix["counters"]["role_granted"], 0)
        self.assertEqual(matrix["counters"]["effective"], 0)
        self.assertTrue(all(r["role_source"] == "" for r in matrix["rows"]))

    # J) the legacy permission_toggles / permissions_json path is untouched
    def test_j_legacy_permission_toggles_unchanged(self):
        from saas.utils.registry import build_permission_matrix_for_user
        self._grant_graph("supplier")
        legacy_blob = {"portal.view_invoices": True, "portal.place_orders": False}
        self.user.permissions_json = dict(legacy_blob)
        self.user.save(update_fields=["permissions_json"])

        build_permission_matrix_for_user(self.user)

        self.user.refresh_from_db()
        self.assertEqual(self.user.permissions_json, legacy_blob)
        # No APGS write leaked in from the read-only path.
        self.assertEqual(
            self.user.__class__.objects.get(id=self.user.id).billing_role_type, ""
        )

    # K) quick presets are byte-for-byte identical to the legacy definition
    def test_k_quick_presets_unchanged(self):
        from pathlib import Path
        from django.conf import settings
        source = None
        for d in settings.TEMPLATES:
            for base in d.get("DIRS", []):
                p = Path(base) / "billing" / "user_form.html"
                if p.exists():
                    source = p.read_text(encoding="utf-8")
                    break
            if source:
                break
            if d.get("APP_DIRS"):
                import billing
                p = Path(billing.__file__).resolve().parent / "templates" / "billing" / "user_form.html"
                if p.exists():
                    source = p.read_text(encoding="utf-8")
                    break
        self.assertIsNotNone(source)
        # The PRESETS object and its apply semantics must be untouched.
        self.assertIn("const PRESETS = {", source)
        self.assertIn("perm_on: [", source)
        self.assertIn("perm_off: [", source)
        self.assertIn("feature_on: [", source)
        self.assertIn("feature_off: [", source)
        self.assertIn("presetPortalOn", source)
        self.assertIn("presetPortalOff", source)
        # The preset definitions themselves still live in the view, unchanged.
        import billing.views as billing_views
        import inspect
        view_source = inspect.getsource(billing_views.users_edit)
        self.assertIn("quick_presets = [", view_source)
        for preset_id in (
            "customer_basic", "customer_full", "supplier_basic",
            "vendor_basic", "field_agent_basic", "sub_user_viewer",
        ):
            self.assertIn(f'"{preset_id}"', view_source)
        # The matrix section must not have altered the legacy permission keys.
        legacy_perm_keys = [
            "portal.view_invoices", "portal.view_reports",
            "portal.place_orders", "portal.make_payments",
            "billing.user.view_reports", "billing.user.manage_billing",
            "billing.user.manage_subusers", "billing.user.manage_locations",
            "billing.user.manage_api_keys",
        ]
        for key in legacy_perm_keys:
            self.assertIn(f'("{key}"', view_source)

    # L) rendering the billing user edit page does not change DB state
    def test_l_page_render_does_not_change_db(self):
        from saas.models import PermissionNode, RoleTemplate, UserPermissionGraph, UserPermissionOverride

        self._grant_graph("supplier")

        def fingerprint():
            snap = {
                "nodes": list(PermissionNode.objects.values_list("id", "key", "is_active")),
                "templates": list(RoleTemplate.objects.values_list("id", "key", "is_active")),
                "graphs": list(
                    UserPermissionGraph.objects.values_list("id", "user_id", "role_id", "seller_id", "is_active", "inherit_from_owner")
                ),
                "overrides": list(
                    UserPermissionOverride.objects.values_list("id", "user_id", "seller_id", "permission_id", "effect", "note")
                ),
                "user": list(
                    self.user.__class__.objects.filter(id=self.user.id).values_list(
                        "permissions_json", "primary_role", "billing_role_type", "billing_child_role"
                    )
                ),
            }
            return snap

        before = fingerprint()
        self.client.force_login(self.owner)
        response = self.client.get(f"/billing/users/{self.user.id}/edit/")
        self.assertEqual(response.status_code, 200)
        after = fingerprint()

        self.assertEqual(before["nodes"], after["nodes"])
        self.assertEqual(before["templates"], after["templates"])
        self.assertEqual(before["graphs"], after["graphs"])
        self.assertEqual(before["overrides"], after["overrides"])
        self.assertEqual(before["user"], after["user"])

    # M) matrix `effective` agrees with apgs_has_permission() for allow/deny cases
    def test_m_effective_agrees_with_apgs_has_permission(self):
        from saas.models import PermissionNode, UserPermissionOverride
        from saas.utils.apgs import apgs_has_permission
        from saas.utils.registry import build_permission_matrix_for_user
        self._grant_graph("supplier")
        # A granted key -> explicit deny, and a non-granted key -> explicit allow.
        UserPermissionOverride.objects.create(
            user=self.user,
            permission=PermissionNode.objects.get(key="orders_view"),
            effect=UserPermissionOverride.EFFECT_DENY,
            note="manual",
        )
        UserPermissionOverride.objects.create(
            user=self.user,
            permission=PermissionNode.objects.get(key="analytics_approve"),
            effect=UserPermissionOverride.EFFECT_ALLOW,
            note="manual",
        )
        matrix = build_permission_matrix_for_user(self.user)
        self.assertFalse(self._row_by_key(matrix, "orders_view")["effective"])
        self.assertTrue(self._row_by_key(matrix, "analytics_approve")["effective"])
        for r in matrix["rows"]:
            self.assertEqual(
                r["effective"], apgs_has_permission(self.user, r["key"]), msg=r["key"]
            )

    # N) seller-scoped overrides win over global (seller=NULL) overrides
    def test_n_seller_and_global_scope_respected(self):
        from saas.models import PermissionNode, UserPermissionOverride
        from saas.utils.apgs import apgs_has_permission
        from saas.utils.registry import build_permission_matrix_for_user
        from vendors.models import Vendor

        vendor = Vendor.objects.create(owner=self.owner, name="Matrix Vendor", subdomain="matrix-vendor")
        perm = PermissionNode.objects.get(key="orders_view")
        # Global allow, seller-specific deny -> the seller scope must win.
        UserPermissionOverride.objects.create(
            user=self.user, permission=perm, effect=UserPermissionOverride.EFFECT_ALLOW, note="global"
        )
        UserPermissionOverride.objects.create(
            user=self.user, seller=vendor, permission=perm, effect=UserPermissionOverride.EFFECT_DENY, note="seller"
        )

        scoped = build_permission_matrix_for_user(self.user, seller=vendor)
        row = self._row_by_key(scoped, "orders_view")
        self.assertEqual(row["override_effect"], "deny")
        self.assertFalse(row["effective"])
        self.assertFalse(apgs_has_permission(self.user, "orders_view", seller_id=vendor.id))

        # A different (unrelated) seller scope must not see the other seller's row.
        other_owner = get_user_model().objects.create_user(
            email="matrix_other_owner@example.com",
            password="pass12345",
            username="matrix_other_owner",
            mobile="9980003333",
        )
        other = Vendor.objects.create(owner=other_owner, name="Other Vendor", subdomain="other-vendor")
        unscoped = build_permission_matrix_for_user(self.user, seller=other)
        row2 = self._row_by_key(unscoped, "orders_view")
        self.assertEqual(row2["override_effect"], "allow")
        self.assertTrue(row2["effective"])
        self.assertTrue(apgs_has_permission(self.user, "orders_view", seller_id=other.id))

        # And the helper must not have created anything.
        self.assertEqual(UserPermissionOverride.objects.filter(user=self.user).count(), 2)

    # O) owner inheritance is represented consistently with APGS
    def test_o_owner_inheritance_consistent_with_apgs(self):
        from saas.models import UserPermissionGraph
        from saas.utils.apgs import apgs_has_permission
        from saas.utils.registry import build_permission_matrix_for_user
        # Owner carries the accountant role; the member graph inherits from owner.
        # `reports_view` is granted by accountant but NOT by the member's supplier role.
        self.owner.primary_role = "accountant"
        self.owner.save(update_fields=["primary_role"])
        self._grant_graph("supplier", inherit=True)

        matrix = build_permission_matrix_for_user(self.user)
        # `reports_view` is granted by the inherited owner role, not by supplier.
        row = self._row_by_key(matrix, "reports_view")
        self.assertFalse(row["role_granted"])
        self.assertTrue(row["effective"])
        self.assertTrue(apgs_has_permission(self.user, "reports_view"))
        # With inheritance switched off the inherited grant must disappear.
        UserPermissionGraph.objects.filter(user=self.user).update(inherit_from_owner=False)
        matrix2 = build_permission_matrix_for_user(self.user)
        self.assertFalse(self._row_by_key(matrix2, "reports_view")["effective"])
        self.assertFalse(apgs_has_permission(self.user, "reports_view"))
