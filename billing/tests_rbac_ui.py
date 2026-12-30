"""
Step 2B-B tests — interactive Enterprise RBAC admin UI.

Covers:
  * rendering of the Access page + RBAC matrix (86 nodes, role source, counters)
  * individual allow / deny / reset through the single-permission endpoint
  * bulk allow / deny / reset, filtered selection, module bulk
  * role template assignment + override preservation
  * drag & drop semantics (Available -> Assigned == ALLOW, back == RESET)
  * security: CSRF, cross-user access, invalid permission keys, DB invariants
  * read-only guarantees: rendering the page writes nothing
"""

import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from saas.models import (
    PermissionNode,
    RoleTemplate,
    RoleTemplatePermission,
    UserPermissionGraph,
    UserPermissionOverride,
)


class RbacUiTestBase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )

        SeedCommand().handle()
        cls.owner = None

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            email="rbac_ui_owner@example.com",
            password="pass12345",
            username="rbac_ui_owner",
            mobile="9970001111",
        )
        # The Access page is owner-gated exactly like the real UI.
        self.owner.is_staff = True
        self.owner.save(update_fields=["is_staff"])

        self.member = User.objects.create_user(
            email="rbac_ui_member@example.com",
            password="pass12345",
            username="rbac_ui_member",
            mobile="9970002222",
        )
        self.member.parent = self.owner
        self.member.save(update_fields=["parent"])

        self.client.force_login(self.owner)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def url(self, name):
        return reverse("billing:" + name, kwargs={"user_id": self.member.id})

    def post_json(self, name, payload, *, client=None):
        c = client or self.client
        return c.post(
            self.url(name),
            data=json.dumps(payload),
            content_type="application/json",
        )

    def grant_role(self, role_key, *, user=None):
        role = RoleTemplate.objects.get(key=role_key, is_active=True)
        return UserPermissionGraph.objects.create(
            user=user or self.member, role=role, seller=None, inherit_from_owner=True, is_active=True
        )

    def override_effect(self, key, *, user=None):
        row = UserPermissionOverride.objects.filter(
            user=user or self.member, seller__isnull=True, permission__key=key
        ).first()
        return row.effect if row else "none"

    def matrix_row(self, key, matrix=None):
        from enterprise_control.rbac_ui import build_rbac_ui_payload

        payload = matrix or build_rbac_ui_payload(
            self.member, seller=getattr(self.member, "seller", None)
        )
        for r in payload["rows"]:
            if r["key"] == key:
                return r
        return None

    def refresh_matrix(self):
        return json.loads(self.client.get(self.url("rbac_matrix")).content.decode("utf-8"))


class RbacUiRenderingTests(RbacUiTestBase):
    """1-5. Rendering."""

    def test_1_access_page_renders(self):
        res = self.client.get(reverse("billing:users_edit", kwargs={"user_id": self.member.id}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Enterprise RBAC")
        self.assertContains(res, "LIVE RBAC")

    def test_2_rbac_matrix_renders_all_active_nodes(self):
        res = self.client.get(reverse("billing:users_edit", kwargs={"user_id": self.member.id}))
        self.assertEqual(res.status_code, 200)
        total = PermissionNode.objects.filter(is_active=True).count()
        self.assertEqual(total, 86)
        # Every active node key must appear in the rendered matrix.
        for key in PermissionNode.objects.filter(is_active=True).values_list("key", flat=True):
            self.assertContains(res, f'data-key="{key}"')
        self.assertEqual(res.content.decode("utf-8").count('class="rbac-row"'), total)

    def test_3_role_source_renders(self):
        self.grant_role("supplier")
        res = self.client.get(reverse("billing:users_edit", kwargs={"user_id": self.member.id}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Supplier")          # role label
        self.assertContains(res, 'data-role-effect="allow"')
        self.assertContains(res, 'data-role-key="supplier"')

    def test_4_counters_render_and_match_payload(self):
        res = self.client.get(reverse("billing:users_edit", kwargs={"user_id": self.member.id}))
        self.assertEqual(res.status_code, 200)
        for cid in ("cntTotal", "cntAllow", "cntDeny", "cntEffective", "cntInherited",
                    "cntNotAssigned", "cntSelected", "cntUnsaved", "cntRoleGranted"):
            self.assertContains(res, f'id="{cid}"')

    def test_5_matrix_endpoint_returns_counters_and_rows(self):
        self.grant_role("supplier")
        data = self.refresh_matrix()
        self.assertTrue(data["success"])
        self.assertEqual(data["counters"]["total"], 86)
        self.assertEqual(len(data["matrix"]["rows"]), 86)
        self.assertEqual(data["matrix"]["role"]["key"], "supplier")
        self.assertTrue(data["matrix"]["role"]["is_system"])
        self.assertGreater(data["matrix"]["role"]["granted_count"], 0)
        # Platform gates are derived from the real nodes, never hard-coded.
        plat = {p["platform"] for p in data["matrix"]["platforms"]}
        self.assertTrue({"web", "app", "pos", "kiosk", "api"}.issubset(plat))

    def test_rbac_payload_declares_abac_extension_point(self):
        data = self.refresh_matrix()
        for row in data["matrix"]["rows"]:
            self.assertIn("conditions", row)
            self.assertEqual(row["conditions"], [])


class RbacUiIndividualTests(RbacUiTestBase):
    """6-9. Individual UI actions."""

    def test_6_allow_creates_explicit_allow_override(self):
        res = self.post_json("rbac_permissions", {"key": "orders_view", "effect": "allow"})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])
        self.assertEqual(self.override_effect("orders_view"), "allow")
        row = self.matrix_row("orders_view")
        self.assertEqual(row["override_effect"], "allow")
        self.assertTrue(row["effective"])

    def test_7_deny_is_not_none(self):
        self.grant_role("supplier")
        res = self.post_json("rbac_permissions", {"key": "orders_view", "effect": "deny"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.override_effect("orders_view"), "deny")
        row = self.matrix_row("orders_view")
        self.assertEqual(row["override_effect"], "deny")
        self.assertFalse(row["effective"])

    def test_8_reset_removes_the_override_row(self):
        self.post_json("rbac_permissions", {"key": "orders_view", "effect": "allow"})
        res = self.post_json("rbac_permissions", {"key": "orders_view", "effect": "none"})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(
            UserPermissionOverride.objects.filter(
                user=self.member, permission__key="orders_view", effect="allow"
            ).exists()
        )
        self.assertEqual(self.override_effect("orders_view"), "none")
        self.assertEqual(self.matrix_row("orders_view")["override_effect"], "none")

    def test_9_invalid_effect_and_unknown_key_rejected(self):
        res = self.post_json("rbac_permissions", {"key": "orders_view", "effect": "maybe"})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])

        res = self.post_json("rbac_permissions", {"key": "does_not_exist", "effect": "allow"})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        self.assertEqual(self.override_effect("orders_view"), "none")


class RbacUiBulkTests(RbacUiTestBase):
    """10-15. Bulk operations."""

    KEYS = ["orders_view", "orders_create", "orders_edit"]

    def test_10_11_12_bulk_allow_deny(self):
        res = self.post_json("rbac_bulk", {"changes": [{"key": k, "effect": "allow"} for k in self.KEYS]})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["changed"], 3)
        for k in self.KEYS:
            self.assertEqual(self.override_effect(k), "allow")

        res = self.post_json("rbac_bulk", {"changes": [{"key": k, "effect": "deny"} for k in self.KEYS]})
        self.assertEqual(res.json()["changed"], 3)
        for k in self.KEYS:
            self.assertEqual(self.override_effect(k), "deny")

    def test_13_bulk_reset_removes_all_rows(self):
        self.post_json("rbac_bulk", {"changes": [{"key": k, "effect": "allow"} for k in self.KEYS]})
        res = self.post_json("rbac_reset", {"keys": self.KEYS})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["changed"], 3)
        for k in self.KEYS:
            self.assertEqual(self.override_effect(k), "none")

    def test_14_bulk_only_touches_submitted_keys(self):
        self.post_json("rbac_bulk", {
            "changes": [
                {"key": "orders_view", "effect": "allow"},
                {"key": "billing_view", "effect": "allow"},
            ]
        })
        # Simulate "current filtered results == orders only".
        res = self.post_json("rbac_bulk", {
            "changes": [{"key": "orders_view", "effect": "deny"}]
        })
        self.assertTrue(res.json()["success"])
        self.assertEqual(self.override_effect("orders_view"), "deny")
        self.assertEqual(self.override_effect("billing_view"), "allow")
        # Untouched permissions stay untouched.
        self.assertEqual(self.override_effect("orders_create"), "none")

    def test_15_module_bulk_uses_one_bulk_call(self):
        from unittest import mock

        from enterprise_control import rbac_service

        orders_keys = list(
            PermissionNode.objects.filter(is_active=True, module="orders")
            .values_list("key", flat=True)
        )
        self.assertEqual(len(orders_keys), 7)
        with mock.patch.object(
            rbac_service, "bulk_set_user_permissions", wraps=rbac_service.bulk_set_user_permissions
        ) as spy:
            res = self.post_json("rbac_bulk", {
                "changes": [{"key": k, "effect": "allow"} for k in orders_keys]
            })
        self.assertTrue(res.json()["success"])
        # ONE backend call for the whole module — never 7 AJAX round-trips.
        self.assertEqual(spy.call_count, 1)
        for k in orders_keys:
            self.assertEqual(self.override_effect(k), "allow")

    def test_bulk_is_atomic_when_one_key_is_invalid(self):
        before = self.override_effect("orders_view")
        res = self.post_json("rbac_bulk", {"changes": [
            {"key": "orders_view", "effect": "allow"},
            {"key": "not_a_real_permission", "effect": "allow"},
        ]})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        # Nothing was written.
        self.assertEqual(self.override_effect("orders_view"), before)

    def test_bulk_with_empty_changes_is_rejected(self):
        res = self.post_json("rbac_bulk", {"changes": []})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])


class RbacUiRoleTests(RbacUiTestBase):
    """16-17. Role template assignment."""

    def test_16_role_assignment_works(self):
        res = self.post_json("rbac_role", {"role": "supplier", "inherit_from_owner": True})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertTrue(body["overrides_preserved"])
        self.assertTrue(body["legacy_fields_untouched"])
        graph = UserPermissionGraph.objects.filter(user=self.member, is_active=True).first()
        self.assertIsNotNone(graph)
        self.assertEqual(graph.role.key, "supplier")
        self.assertEqual(body["matrix"]["role"]["key"], "supplier")

    def test_17_role_assignment_preserves_existing_overrides(self):
        self.post_json("rbac_bulk", {"changes": [
            {"key": "orders_view", "effect": "deny"},
            {"key": "analytics_view", "effect": "allow"},
        ]})
        self.member.refresh_from_db()
        legacy_blob = {"portal.view_invoices": True}
        self.member.permissions_json = dict(legacy_blob)
        self.member.billing_role_type = "supplier"
        self.member.billing_child_role = "sales_executive"
        self.member.primary_role = "staff"
        self.member.save(update_fields=["permissions_json", "billing_role_type",
                                         "billing_child_role", "primary_role"])

        res = self.post_json("rbac_role", {"role": "accountant"})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["overrides_preserved"])

        self.member.refresh_from_db()
        self.assertEqual(self.override_effect("orders_view"), "deny")
        self.assertEqual(self.override_effect("analytics_view"), "allow")
        # Legacy billing fields must be untouched by the RBAC role path.
        self.assertEqual(self.member.permissions_json, legacy_blob)
        self.assertEqual(self.member.billing_role_type, "supplier")
        self.assertEqual(self.member.billing_child_role, "sales_executive")
        self.assertEqual(self.member.primary_role, "staff")

    def test_unknown_role_rejected(self):
        res = self.post_json("rbac_role", {"role": "not_a_role"})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        self.assertFalse(UserPermissionGraph.objects.filter(user=self.member).exists())


class RbacUiDragDropTests(RbacUiTestBase):
    """
    18-20. Drag & drop.

    Drag & drop has no backend of its own: Available -> Assigned stages ALLOW
    and Assigned -> Available stages RESET through the SAME single-permission
    endpoint the tri-state control uses.
    """

    def test_18_drag_available_to_assigned_results_in_allow(self):
        res = self.post_json("rbac_permissions", {"key": "inventory_edit", "effect": "allow"})
        self.assertTrue(res.json()["success"])
        self.assertEqual(self.override_effect("inventory_edit"), "allow")
        self.assertTrue(self.matrix_row("inventory_edit")["effective"])

    def test_19_drag_assigned_to_available_results_in_reset(self):
        self.post_json("rbac_permissions", {"key": "inventory_edit", "effect": "allow"})
        res = self.post_json("rbac_permissions", {"key": "inventory_edit", "effect": "none"})
        self.assertTrue(res.json()["success"])
        self.assertEqual(self.override_effect("inventory_edit"), "none")
        self.assertFalse(
            UserPermissionOverride.objects.filter(
                user=self.member, permission__key="inventory_edit"
            ).exists()
        )

    def test_20_unauthorized_drag_write_rejected(self):
        other = get_user_model().objects.create_user(
            email="rbac_ui_other@example.com", password="pass12345",
            username="rbac_ui_other", mobile="9970003333",
        )
        other.is_staff = True
        other.save(update_fields=["is_staff"])
        self.client.force_login(other)
        res = self.post_json("rbac_permissions", {"key": "inventory_edit", "effect": "allow"})
        self.assertEqual(res.status_code, 404)
        self.assertFalse(res.json()["success"])
        self.assertEqual(self.override_effect("inventory_edit"), "none")


class RbacUiSecurityTests(RbacUiTestBase):
    """21-23. Security."""

    def test_21_csrf_is_required(self):
        self.client.logout()
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        res = csrf_client.post(
            self.url("rbac_permissions"),
            data=json.dumps({"key": "orders_view", "effect": "allow"}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.override_effect("orders_view"), "none")

        res = csrf_client.post(
            self.url("rbac_bulk"),
            data=json.dumps({"changes": [{"key": "orders_view", "effect": "allow"}]}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 403)
        res = csrf_client.post(self.url("rbac_role"), data=json.dumps({"role": "supplier"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)
        self.assertFalse(UserPermissionGraph.objects.filter(user=self.member).exists())

    def test_22_unauthenticated_and_unauthorized_actor_blocked(self):
        self.client.logout()
        res = self.client.post(
            self.url("rbac_permissions"),
            data=json.dumps({"key": "orders_view", "effect": "allow"}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 302)  # login redirect

        stranger = get_user_model().objects.create_user(
            email="rbac_ui_stranger@example.com", password="pass12345",
            username="rbac_ui_stranger", mobile="9970004444",
        )
        self.client.force_login(stranger)
        res = self.client.post(
            self.url("rbac_permissions"),
            data=json.dumps({"key": "orders_view", "effect": "allow"}),
            content_type="application/json",
        )
        self.assertIn(res.status_code, (403, 404))
        self.assertEqual(self.override_effect("orders_view"), "none")

    def test_23_invalid_permission_key_rejected_everywhere(self):
        res = self.post_json("rbac_bulk", {"changes": [{"key": "billing.pwn", "effect": "allow"}]})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        res = self.post_json("rbac_reset", {"keys": ["nope_not_here"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["changed"], 0)

    def test_inactive_permission_node_is_rejected(self):
        node = PermissionNode.objects.get(key="orders_view")
        node.is_active = False
        node.save(update_fields=["is_active"])
        try:
            res = self.post_json("rbac_permissions", {"key": "orders_view", "effect": "allow"})
            self.assertEqual(res.status_code, 400)
            self.assertFalse(res.json()["success"])
        finally:
            node.is_active = True
            node.save(update_fields=["is_active"])

    def test_write_endpoints_reject_get(self):
        res = self.client.get(self.url("rbac_bulk"))
        self.assertEqual(res.status_code, 405)
        res = self.client.get(self.url("rbac_role"))
        self.assertEqual(res.status_code, 405)


class RbacUiRegressionTests(RbacUiTestBase):
    """24-26 + read-only guarantees."""

    def test_24_rendering_writes_nothing(self):
        self.grant_role("supplier")

        def fingerprint():
            return {
                "nodes": list(PermissionNode.objects.values_list("id", "key", "is_active")),
                "templates": list(RoleTemplate.objects.values_list("id", "key", "is_active")),
                "graphs": list(UserPermissionGraph.objects.values_list(
                    "id", "user_id", "role_id", "seller_id", "is_active", "inherit_from_owner")),
                "overrides": list(UserPermissionOverride.objects.values_list(
                    "id", "user_id", "seller_id", "permission_id", "effect", "note")),
                "edges": list(RoleTemplatePermission.objects.values_list("id", "role_id", "permission_id", "effect")),
                "user": list(get_user_model().objects.filter(id=self.member.id).values_list(
                    "permissions_json", "primary_role", "billing_role_type", "billing_child_role")),
            }

        before = fingerprint()
        self.client.get(reverse("billing:users_edit", kwargs={"user_id": self.member.id}))
        self.client.get(self.url("rbac_matrix"))
        after = fingerprint()
        self.assertEqual(before, after)

    def test_25_legacy_access_tab_content_preserved(self):
        res = self.client.get(reverse("billing:users_edit", kwargs={"user_id": self.member.id}))
        html = res.content.decode("utf-8")
        # Quick Setup, the legacy allow-list permissions, the legacy feature
        # matrix and the legacy save form must all still be there.
        self.assertIn('id="presetSelect"', html)
        self.assertIn('id="presetApply"', html)
        self.assertIn('id="presetPortalOn"', html)
        self.assertIn('id="presetPortalOff"', html)
        self.assertIn("const PRESETS = {", html)
        self.assertIn('id="permSearch"', html)
        self.assertIn('id="featureSearch"', html)
        self.assertIn("perm__portal.view_invoices", html)
        self.assertIn("feature__", html)
        self.assertIn('name="action" value="save"', html)
        self.assertIn("Features & Services", html)

    def test_26_scripts_live_inside_a_rendered_template_block(self):
        """
        Step 2A defect: the <script> block sat outside {% block billing_content %}
        so the parent template dropped it. It must now be inside a real block.
        """
        from pathlib import Path

        from django.conf import settings

        import billing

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
                p = Path(billing.__file__).resolve().parent / "templates" / "billing" / "user_form.html"
                if p.exists():
                    source = p.read_text(encoding="utf-8")
                    break
        self.assertIsNotNone(source)
        self.assertIn("{% block extra_js %}", source)
        # The legacy script must be *after* the block opening.
        self.assertLess(source.index("{% block extra_js %}"), source.index("const PRESETS = {"))
        # Rendered page must actually contain the script.
        html = self.client.get(
            reverse("billing:users_edit", kwargs={"user_id": self.member.id})
        ).content.decode("utf-8")
        self.assertIn("const PRESETS = {", html)
        self.assertIn("rbacSave", html)
        self.assertIn("setEffect", html)

    def test_27_legacy_permission_json_bridge_untouched_by_rbac_writes(self):
        self.member.permissions_json = {"portal.view_invoices": True}
        self.member.save(update_fields=["permissions_json"])
        self.post_json("rbac_bulk", {"changes": [{"key": "orders_view", "effect": "allow"}]})
        self.member.refresh_from_db()
        self.assertEqual(self.member.permissions_json, {"portal.view_invoices": True})

    def test_28_auto_created_none_rows_are_reported_not_reinterpreted(self):
        """
        Step 2B-A audit: legacy `note="auto"` override rows exist in live data.
        They must be displayed as "not assigned", never as an explicit deny,
        and must not be deleted just by rendering the page.
        """
        PermissionOverride = UserPermissionOverride
        PermissionOverride.objects.create(
            user=self.member,
            permission=PermissionNode.objects.get(key="crm_view"),
            effect=PermissionOverride.EFFECT_NONE,
            note="auto",
        )
        row = self.matrix_row("crm_view")
        self.assertEqual(row["override_effect"], "none")
        self.assertTrue(PermissionOverride.objects.filter(
            user=self.member, permission__key="crm_view", note="auto").exists())
