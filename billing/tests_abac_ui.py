"""
Step 2C-B tests — the visual (JSON-free) RBAC + ABAC admin UI.

Covers:
  * page rendering: matrix badges, drawer, builder, Test Access, no JSON controls
  * the visual condition builder end to end (add / edit / delete / disable /
    priority / ALL / ANY / allow / deny)
  * seller scope, user scope and role scope
  * Test Access and the upgraded "Why?" chain, including the RBAC-deny and
    ABAC-fail cases
  * security: CSRF, unauthenticated, wrong seller, unlinked user, invalid
    PermissionNode, invalid operator / field / value, GET-on-POST rejection,
    and the "writes only through the service layer" contract
  * the Step 2B-B RBAC surface still works unchanged
"""

import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase
from django.urls import reverse

from enterprise_control.models import ABACRule
from saas.models import PermissionNode, RoleTemplate, UserPermissionGraph


class AbacUiTestBase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )

        SeedCommand().handle()

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            email="abac_ui_owner@example.com",
            password="pass12345",
            username="abac_ui_owner",
            mobile="9970005555",
        )
        self.owner.is_staff = True
        self.owner.save(update_fields=["is_staff"])

        self.member = User.objects.create_user(
            email="abac_ui_member@example.com",
            password="pass12345",
            username="abac_ui_member",
            mobile="9970006666",
        )
        self.member.parent = self.owner
        self.member.save(update_fields=["parent"])

        # Baseline RBAC: the member may edit orders, so ABAC has something to
        # narrow.  Done through the canonical service, never by hand.
        from enterprise_control.rbac_service import set_user_permission

        for key in ("orders_view", "orders_edit", "orders_create"):
            set_user_permission(self.member, key, "allow", actor=self.owner, note="test-baseline")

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

    def rules_for(self, key):
        from enterprise_control.models import ABACRule

        return list(
            ABACRule.objects.filter(permission_node__key=key).order_by("-priority", "id")
        )

    def make_rule(self, **kwargs):
        from enterprise_control.abac_service import create_abac_rule

        payload = dict(
            permission=kwargs.pop("permission", "orders_edit"),
            actor=self.owner,
            effect=kwargs.pop("effect", "allow"),
            conditions=kwargs.pop("conditions", [{"operator": "branch_match"}]),
            logic=kwargs.pop("logic", "all"),
            priority=kwargs.pop("priority", 100),
            seller=kwargs.pop("seller", None),
        )
        payload.update(kwargs)
        result = create_abac_rule(**payload)
        self.assertTrue(result.success, result.error)
        return ABACRule.objects.get(pk=result.rule_id)

    def edit_url(self):
        return reverse("billing:users_edit", kwargs={"user_id": self.member.id})

    def make_vendor(self, name, subdomain):
        from vendors.models import Vendor

        return Vendor.objects.create(
            owner=self.owner, name=name, slug=subdomain, subdomain=subdomain,
        )


# ===========================================================================
# 1. Rendering — badges, drawer, builder, no JSON editing surface
# ===========================================================================
class AbacUiRenderingTests(AbacUiTestBase):
    def test_1_page_renders_with_the_full_console(self):
        res = self.client.get(self.edit_url())
        self.assertEqual(res.status_code, 200)
        html = res.content.decode("utf-8")
        for marker in (
            "Enterprise Access Control",
            "LIVE RBAC",
            "LIVE ABAC",
            'id="rbacCard"',
            'id="accDrawer"',
            'id="accBuilderModal"',
            'id="accTestModal"',
            'id="rbacAbacFilter"',
            'id="accAbacBulk"',
            'id="accRuleList"',
            "rbac_abac_ui.js",
            "rbac_abac_ui.css",
        ):
            self.assertIn(marker, html, marker)

    def test_2_no_raw_json_editing_surface_for_normal_users(self):
        """No textarea / input may let an administrator type condition JSON."""
        res = self.client.get(self.edit_url())
        html = res.content.decode("utf-8")
        for forbidden in (
            "conditions_json",
            "rule_json",
            "permission_json",
            "conditions_json_textarea",
        ):
            self.assertNotIn(forbidden, html, forbidden)
        # The three json_script payloads are read-only bootstrap data, never a
        # form control an admin can edit.
        self.assertNotIn('<textarea', html)
        # Canonical operator tokens must not leak into the markup either.
        for token in ("field_lte", "field_equals", "user_field_equals_object_field"):
            self.assertNotIn(token, html, token)

    def test_3_matrix_rows_carry_a_visual_abac_badge(self):
        self.make_rule(permission="orders_edit", conditions=[{"operator": "branch_match"}])
        res = self.client.get(self.edit_url())
        html = res.content.decode("utf-8")
        self.assertIn('data-abac-badge', html)
        self.assertIn('data-abac-search', html)
        self.assertIn('data-result-badge', html)
        self.assertIn('acc-badge--warning', html)
        self.assertIn("ABAC Restricted", html)

    def test_4_matrix_abac_summary_is_present_in_the_payload(self):
        from enterprise_control.rbac_ui import build_rbac_ui_payload

        self.make_rule(permission="orders_edit")
        payload = build_rbac_ui_payload(self.member, seller=getattr(self.member, "seller", None))
        by_key = {r["key"]: r for r in payload["rows"]}
        self.assertEqual(by_key["orders_edit"]["abac"]["state"], "restricted")
        self.assertEqual(by_key["orders_edit"]["abac"]["allow"], 1)
        self.assertEqual(by_key["orders_view"]["abac"]["state"], "none")
        self.assertEqual(payload["counters"]["abac_rules"], 1)
        self.assertEqual(payload["counters"]["abac_allow"], 1)

    def test_5_abac_payload_endpoint_is_one_batched_read(self):
        res = self.client.get(self.url("abac_payload"))
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertIn("rules", body["abac"])
        self.assertIn("catalog", body["abac"])
        self.assertIn("counters", body["abac"])
        self.assertIn("objects", body["abac"]["catalog"])
        self.assertIn("presets", body["abac"]["catalog"])
        self.assertTrue(body["abac"]["catalog"]["objects"][0]["label"])

    def test_6_matrix_page_query_count_stays_constant(self):
        """Step 2C-A's N+1 fix must not regress: the ABAC layer adds a constant
        number of queries regardless of how many permissions exist."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from enterprise_control.rbac_ui import build_rbac_ui_payload
        from enterprise_control.abac_ui import build_abac_ui_payload

        seller = getattr(self.member, "seller", None)
        keys = [r["key"] for r in build_rbac_ui_payload(self.member, seller=seller)["rows"]]

        with CaptureQueriesContext(connection) as small:
            build_abac_ui_payload(self.member, seller=seller, permission_keys=keys[:5])
        with CaptureQueriesContext(connection) as large:
            build_abac_ui_payload(self.member, seller=seller, permission_keys=keys)
        small_n, large_n = len(small.captured_queries), len(large.captured_queries)
        self.assertLessEqual(
            abs(large_n - small_n), 1,
            f"ABAC payload query count must not scale with the number of keys "
            f"(5 keys={small_n}, {len(keys)} keys={large_n})",
        )


# ===========================================================================
# 2. The visual condition builder
# ===========================================================================
class AbacUiBuilderTests(AbacUiTestBase):
    def test_10_create_rule_with_owner_preset(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "effect": "allow",
            "logic": "all",
            "priority": 100,
            "target": {"scope": "user"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 200, res.content[:400])
        body = res.json()
        self.assertTrue(body["success"], body)
        rules = self.rules_for("orders_edit")
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].conditions, [{"operator": "object_owner"}])
        self.assertEqual(rules[0].user_id, self.member.id)
        self.assertEqual(body["abac"]["counters"]["active"], 1)

    def test_11_create_rule_with_amount_limit_and_branch(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_create",
            "effect": "allow",
            "logic": "all",
            "priority": 120,
            "target": {"scope": "user"},
            "conditions": [
                {"type": "preset", "preset": "my_branch"},
                {"type": "compare", "object": "order", "attribute": "amount",
                 "operator": "lte", "value": "50,000"},
            ],
        })
        self.assertEqual(res.status_code, 200, res.content[:400])
        self.assertTrue(res.json()["success"])
        rule = self.rules_for("orders_create")[0]
        self.assertEqual(rule.priority, 120)
        self.assertEqual(
            rule.conditions,
            [{"operator": "branch_match"}, {"operator": "field_lte", "field": "amount", "value": 50000}],
        )

    def test_12_create_rule_deny_effect(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_create",
            "effect": "deny",
            "conditions": [{"type": "compare", "object": "order", "attribute": "status",
                            "operator": "equals", "value": "cancelled"}],
        })
        self.assertEqual(res.status_code, 200)
        rule = self.rules_for("orders_create")[0]
        self.assertEqual(rule.effect, "deny")
        self.assertEqual(rule.conditions, [{"operator": "field_equals", "field": "status", "value": "cancelled"}])

    def test_13_any_logic_round_trips(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "logic": "any",
            "conditions": [
                {"type": "compare", "object": "order", "attribute": "status",
                 "operator": "equals", "value": "pending"},
                {"type": "compare", "object": "order", "attribute": "status",
                 "operator": "equals", "value": "approved"},
            ],
        })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.rules_for("orders_edit")[0].logic, "any")
        # The response exposes the friendly "ANY" label, not the internal token
        # semantics, plus per-condition human text.
        rule = self.rules_for("orders_edit")[0]
        from enterprise_control.abac_ui import serialize_rule

        visual = serialize_rule(rule)
        self.assertEqual(visual["logic_short"], "ANY")
        self.assertEqual(visual["summary"], ["Status equals Pending", "Status equals Approved"])

    def test_14_list_condition_round_trips_as_chips(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "list", "object": "order", "attribute": "status",
                            "operator": "in", "values": ["pending", "approved"]}],
        })
        self.assertEqual(res.status_code, 200)
        rule = self.rules_for("orders_edit")[0]
        self.assertEqual(rule.conditions,
                         [{"operator": "field_in", "field": "status", "value": ["pending", "approved"]}])

    def test_15_relation_condition_round_trips(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "relation", "object": "order", "attribute": "branch_id",
                            "relation_target": "branch_id", "operator": "equals"}],
        })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            self.rules_for("orders_edit")[0].conditions,
            [{"operator": "user_field_equals_object_field",
              "user_field": "branch_id", "object_field": "branch_id"}],
        )

    def test_16_time_window_round_trips(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "time", "start": "2026-01-01", "end": "2026-12-31"}],
        })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            self.rules_for("orders_edit")[0].conditions,
            [{"operator": "time_between", "start": "2026-01-01", "end": "2026-12-31"}],
        )

    def test_17_update_rule_changes_only_supplied_fields(self):
        rule = self.make_rule(permission="orders_edit", priority=100)
        res = self.post_json("abac_rule_update", {"rule_id": rule.pk, "priority": 250})
        self.assertEqual(res.status_code, 200)
        rule.refresh_from_db()
        self.assertEqual(rule.priority, 250)
        self.assertEqual(rule.effect, "allow")
        self.assertEqual(rule.conditions, [{"operator": "branch_match"}])

    def test_18_update_rule_replaces_conditions(self):
        rule = self.make_rule(permission="orders_edit")
        res = self.post_json("abac_rule_update", {
            "rule_id": rule.pk,
            "conditions": [{"type": "compare", "object": "order", "attribute": "amount",
                            "operator": "lt", "value": "1000"}],
        })
        self.assertEqual(res.status_code, 200)
        rule.refresh_from_db()
        self.assertEqual(rule.conditions,
                         [{"operator": "field_lt", "field": "amount", "value": 1000}])

    def test_19_disable_and_re_enable_a_rule(self):
        rule = self.make_rule(permission="orders_edit")
        res = self.post_json("abac_rule_update", {"rule_id": rule.pk, "is_active": False})
        self.assertEqual(res.status_code, 200)
        rule.refresh_from_db()
        self.assertFalse(rule.is_active)
        self.assertEqual(res.json()["abac"]["counters"]["active"], 0)
        self.assertEqual(res.json()["abac"]["counters"]["disabled"], 1)

        res = self.post_json("abac_rule_update", {"rule_id": rule.pk, "is_active": True})
        self.assertEqual(res.status_code, 200)
        rule.refresh_from_db()
        self.assertTrue(rule.is_active)

    def test_20_delete_a_rule(self):
        rule = self.make_rule(permission="orders_edit")
        res = self.post_json("abac_rule_delete", {"rule_id": rule.pk})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_21_duplicate_returns_an_unsaved_draft(self):
        rule = self.make_rule(permission="orders_edit", priority=140)
        before = len(self.rules_for("orders_edit"))
        res = self.post_json("abac_rule_duplicate", {"rule_id": rule.pk})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertIsNone(body["draft"]["id"])
        self.assertTrue(body["draft"]["is_draft"])
        self.assertEqual(body["draft"]["priority"], 140)
        self.assertEqual(len(body["draft"]["conditions"]), 1)
        # Nothing was written.
        self.assertEqual(len(self.rules_for("orders_edit")), before)

    def test_22_multiple_rules_are_listed_newest_priority_first(self):
        self.make_rule(permission="orders_edit", priority=100, effect="allow")
        self.make_rule(permission="orders_edit", priority=200, effect="deny",
                       conditions=[{"operator": "branch_match"}])
        res = self.client.get(self.url("abac_payload"))
        rules = res.json()["abac"]["rules"]["orders_edit"]
        self.assertEqual([r["priority"] for r in rules], [200, 100])
        self.assertEqual([r["effect"] for r in rules], ["deny", "allow"])
        self.assertEqual(res.json()["abac"]["counters"]["allow"], 1)
        self.assertEqual(res.json()["abac"]["counters"]["deny"], 1)

    def test_23_no_rules_state_is_empty(self):
        res = self.client.get(self.url("abac_payload"))
        body = res.json()
        self.assertEqual(body["abac"]["rules"]["orders_edit"], [])
        self.assertEqual(body["abac"]["counters"]["total"], 0)
        self.assertEqual(body["abac"]["counters"]["active"], 0)


# ===========================================================================
# 3. Scopes: user / role / company
# ===========================================================================
class AbacUiScopeTests(AbacUiTestBase):
    def test_30_user_scope_targets_the_managed_user(self):
        self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "target": {"scope": "user"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        rule = self.rules_for("orders_edit")[0]
        self.assertEqual(rule.user_id, self.member.id)
        self.assertIsNone(rule.role_template_id)

    def test_31_role_scope_targets_a_role_template(self):
        self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "target": {"scope": "role", "role_key": "supplier"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        rule = self.rules_for("orders_edit")[0]
        self.assertIsNone(rule.user_id)
        self.assertEqual(rule.role_template.key, "supplier")

    def test_32_company_scope_is_untargeted(self):
        self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "target": {"scope": "company"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        rule = self.rules_for("orders_edit")[0]
        self.assertIsNone(rule.user_id)
        self.assertIsNone(rule.role_template_id)

    def test_33_role_scope_requires_a_role(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "target": {"scope": "role"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_34_unknown_role_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "target": {"scope": "role", "role_key": "not_a_role"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_35_another_users_private_rule_is_never_listed(self):
        """A rule scoped to a *different* user must not appear in this payload."""
        other = get_user_model().objects.create_user(
            email="abac_ui_other@example.com", password="pass12345",
            username="abac_ui_other", mobile="9970007777",
        )
        from enterprise_control.abac_service import create_abac_rule

        create_abac_rule(
            "orders_edit", self.owner,
            effect="allow", conditions=[{"operator": "branch_match"}], user=other,
        )
        res = self.client.get(self.url("abac_payload"))
        self.assertEqual(res.json()["abac"]["rules"]["orders_edit"], [])

def test_36_another_sellers_rule_never_reaches_this_payload(self):
        from enterprise_control.abac_service import create_abac_rule

        other_seller = self.make_vendor("Other Traders", "other-traders-2cb")
        create_abac_rule(
            "orders_edit", self.owner,
            effect="allow", conditions=[{"operator": "branch_match"}], seller=other_seller,
        )
        res = self.client.get(self.url("abac_payload"))
        self.assertEqual(res.json()["abac"]["rules"]["orders_edit"], [])

def test_37_seller_id_from_the_body_is_ignored(self):
        """The seller scope is derived from the target member, never trusted."""
        other_seller = self.make_vendor("Hijack Traders", "hijack-traders-7de")
        self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "seller_id": other_seller.id,
            "target": {"scope": "company"},
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        rule = self.rules_for("orders_edit")[0]
        self.assertIsNone(rule.seller_id)


# ===========================================================================
# 4. Test Access + "Why?"
# ===========================================================================
class AbacUiExplanationTests(AbacUiTestBase):
    def test_40_test_access_rbac_allow_and_abac_pass(self):
        self.make_rule(permission="orders_edit", conditions=[
            {"operator": "field_gte", "field": "amount", "value": 1000},
            {"operator": "field_lte", "field": "amount", "value": 50000},
        ])
        res = self.post_json("abac_test", {
            "permission": "orders_edit",
            "context": {"amount": "40000"},
        })
        self.assertEqual(res.status_code, 200)
        result = res.json()["result"]
        self.assertTrue(result["stages"]["rbac"]["allowed"])
        self.assertEqual(result["final"]["label"], "Allowed")
        self.assertGreaterEqual(result["stages"]["abac"]["passed"], 1)

    def test_41_test_access_rbac_allow_but_abac_fails(self):
        self.make_rule(permission="orders_edit", conditions=[
            {"operator": "field_lte", "field": "amount", "value": 50000},
        ])
        res = self.post_json("abac_test", {
            "permission": "orders_edit",
            "context": {"amount": "75000"},
        })
        self.assertEqual(res.status_code, 200)
        result = res.json()["result"]
        self.assertTrue(result["stages"]["rbac"]["allowed"])
        self.assertEqual(result["final"]["label"], "Denied")
        self.assertEqual(result["stages"]["abac"]["failed"], 1)
        labels = [c["label"] for c in result["stages"]["abac"]["rules"][0]["conditions"]]
        self.assertEqual(labels, ["Amount ≤ ₹50,000"])

    def test_42_test_access_rbac_deny(self):
        res = self.post_json("abac_test", {"permission": "orders_delete", "context": {}})
        self.assertEqual(res.status_code, 200)
        result = res.json()["result"]
        self.assertFalse(result["stages"]["rbac"]["allowed"])
        self.assertEqual(result["final"]["label"], "Denied")
        self.assertEqual(result["headline"], "Why is this denied?")

    def test_43_explain_without_a_record_is_honest(self):
        self.make_rule(permission="orders_edit", conditions=[
            {"operator": "field_lte", "field": "amount", "value": 50000},
        ])
        res = self.client.get(self.url("abac_explain"), {"permission": "orders_edit"})
        self.assertEqual(res.status_code, 200)
        result = res.json()["result"]
        self.assertTrue(result["stages"]["rbac"]["allowed"])
        conditions = result["stages"]["abac"]["rules"][0]["conditions"]
        self.assertEqual(conditions[0]["state"], "pending")
        self.assertEqual(conditions[0]["state_label"], "Needs a record")
        self.assertIn("Test Access", conditions[0]["detail"])

    def test_44_explain_with_a_context_reports_real_values(self):
        self.make_rule(permission="orders_edit", conditions=[
            {"operator": "field_lte", "field": "amount", "value": 50000},
        ])
        res = self.client.get(
            self.url("abac_explain"),
            {"permission": "orders_edit", "ctx": json.dumps({"amount": "75000"})},
        )
        self.assertEqual(res.status_code, 200)
        result = res.json()["result"]
        self.assertTrue(res.json()["has_context"])
        conditions = result["stages"]["abac"]["rules"][0]["conditions"]
        self.assertEqual(conditions[0]["state"], "fail")
        self.assertEqual(conditions[0]["state_label"], "Failed")
        self.assertIn("75,000", conditions[0]["detail"])
        self.assertIn("50,000", conditions[0]["detail"])
        self.assertEqual(result["final"]["label"], "Denied")

    def test_45_explain_rbac_deny_skips_conditions(self):
        self.make_rule(permission="orders_delete", conditions=[{"operator": "branch_match"}])
        res = self.client.get(self.url("abac_explain"), {"permission": "orders_delete"})
        result = res.json()["result"]
        self.assertFalse(result["stages"]["rbac"]["allowed"])
        self.assertEqual(result["final"]["label"], "Denied")
        self.assertIn("never reached", result["stages"]["abac"]["summary"])

    def test_46_explain_rejects_a_missing_permission(self):
        res = self.client.get(self.url("abac_explain"))
        self.assertEqual(res.status_code, 400)

    def test_47_disabled_rule_does_not_constrain_access(self):
        rule = self.make_rule(permission="orders_edit",
                              conditions=[{"operator": "field_lte", "field": "amount", "value": 100}])
        self.post_json("abac_rule_update", {"rule_id": rule.pk, "is_active": False})
        res = self.post_json("abac_test", {
            "permission": "orders_edit", "context": {"amount": "999999"},
        })
        result = res.json()["result"]
        self.assertEqual(result["final"]["label"], "Allowed")
        self.assertEqual(result["rule_count"], 0)


# ===========================================================================
# 5. Security
# ===========================================================================
class AbacUiSecurityTests(AbacUiTestBase):
    MUTATIONS = (
        "abac_rule_create",
        "abac_rule_update",
        "abac_rule_delete",
        "abac_rule_duplicate",
        "abac_test",
    )

    def test_50_csrf_is_required_on_every_mutation(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        for name in self.MUTATIONS:
            res = csrf_client.post(
                self.url(name),
                data=json.dumps({"rule_id": 1, "permission": "orders_edit", "conditions": []}),
                content_type="application/json",
            )
            self.assertEqual(res.status_code, 403, name)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_51_anonymous_is_redirected_to_login(self):
        self.client.logout()
        for name in ("abac_payload", "abac_explain"):
            res = self.client.get(self.url(name))
            self.assertEqual(res.status_code, 302, name)
        res = self.client.post(self.url("abac_rule_create"), data=json.dumps({}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 302)

    def test_52_unlinked_user_is_not_found(self):
        stranger = get_user_model().objects.create_user(
            email="abac_ui_stranger@example.com", password="pass12345",
            username="abac_ui_stranger", mobile="9970008888",
        )
        stranger.is_staff = True
        stranger.save(update_fields=["is_staff"])
        self.client.force_login(stranger)
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 404)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_53_non_staff_actor_cannot_manage(self):
        plain = get_user_model().objects.create_user(
            email="abac_ui_plain@example.com", password="pass12345",
            username="abac_ui_plain", mobile="9970009999",
        )
        plain.parent = self.owner
        plain.save(update_fields=["parent"])
        self.client.force_login(plain)
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertIn(res.status_code, (403, 404))
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_54_write_endpoints_reject_get(self):
        for name in ("abac_rule_create", "abac_rule_update", "abac_rule_delete",
                     "abac_rule_duplicate", "abac_test"):
            res = self.client.get(self.url(name))
            self.assertEqual(res.status_code, 405, name)

    def test_55_invalid_permission_node_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "not_a_real_permission",
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.json()["success"])
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_56_inactive_permission_node_is_rejected(self):
        node = PermissionNode.objects.get(key="orders_edit")
        node.is_active = False
        node.save(update_fields=["is_active"])
        try:
            res = self.post_json("abac_rule_create", {
                "permission": "orders_edit",
                "conditions": [{"type": "preset", "preset": "owner"}],
            })
            self.assertEqual(res.status_code, 400)
        finally:
            node.is_active = True
            node.save(update_fields=["is_active"])

    def test_57_invalid_operator_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "compare", "object": "order", "attribute": "amount",
                            "operator": "__import__", "value": "1"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_58_invalid_field_is_rejected(self):
        for attribute in ("nope", "branch.__class__", "billing.pwn"):
            res = self.post_json("abac_rule_create", {
                "permission": "orders_edit",
                "conditions": [{"type": "compare", "object": "order", "attribute": attribute,
                                "operator": "equals", "value": "1"}],
            })
            self.assertEqual(res.status_code, 400, attribute)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_59_invalid_value_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "compare", "object": "order", "attribute": "amount",
                            "operator": "lte", "value": "not-a-number"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_60_dangerous_value_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "compare", "object": "order", "attribute": "status",
                            "operator": "equals", "value": "eval('x')"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_61_unknown_object_and_condition_type_are_rejected(self):
        for cond in (
            {"type": "compare", "object": "secrets", "attribute": "amount",
             "operator": "equals", "value": "1"},
            {"type": "raw_json", "operator": "object_owner"},
            {"type": "list", "object": "order", "attribute": "status",
             "operator": "in", "values": []},
            {"type": "time", "start": "", "end": ""},
        ):
            res = self.post_json("abac_rule_create", {
                "permission": "orders_edit", "conditions": [cond],
            })
            self.assertEqual(res.status_code, 400, cond)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_62_operator_not_valid_for_the_field_kind_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "compare", "object": "order", "attribute": "amount",
                            "operator": "contains", "value": "500"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_63_invalid_priority_is_rejected(self):
        for value in ("abc", -5, 999999):
            res = self.post_json("abac_rule_create", {
                "permission": "orders_edit",
                "priority": value,
                "conditions": [{"type": "preset", "preset": "owner"}],
            })
            self.assertEqual(res.status_code, 400, value)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_64_invalid_effect_and_logic_are_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit", "effect": "maybe",
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 400)
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit", "logic": "maybe",
            "conditions": [{"type": "preset", "preset": "owner"}],
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_65_rule_belonging_to_another_user_cannot_be_mutated_by_a_stranger(self):
        other = get_user_model().objects.create_user(
            email="abac_ui_owner2@example.com", password="pass12345",
            username="abac_ui_owner2", mobile="9970010000",
        )
        other.parent = self.owner
        other.save(update_fields=["parent"])
        rule = self.make_rule(permission="orders_edit")

        weak = get_user_model().objects.create_user(
            email="abac_ui_weak@example.com", password="pass12345",
            username="abac_ui_weak", mobile="9970011111",
        )
        weak.parent = self.owner
        weak.save(update_fields=["parent"])
        self.client.force_login(weak)
        res = self.post_json("abac_rule_delete", {"rule_id": rule.pk})
        self.assertIn(res.status_code, (403, 404))
        self.assertEqual(len(self.rules_for("orders_edit")), 1)

    def test_66_views_never_write_abacrule_directly(self):
        """Static contract: the views module must not call ABACRule write APIs."""
        import ast
        import inspect
        from pathlib import Path

        import billing.views as views_module

        source = Path(inspect.getfile(views_module)).read_text(encoding="utf-8")
        tree = ast.parse(source)
        offenders = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute)):
                continue
            if node.value.attr != "objects" or node.attr not in ("create", "update", "delete"):
                continue
            if node.value.value.id == "ABACRule":
                offenders.append(ast.unparse(node))
        self.assertEqual(offenders, [], f"direct ABACRule ORM writes found: {offenders}")

    def test_67_service_layer_still_enforces_authorization(self):
        """Bypassing the view must not bypass the service's own gate."""
        from enterprise_control.abac_service import create_abac_rule

        plain = get_user_model().objects.create_user(
            email="abac_ui_plain2@example.com", password="pass12345",
            username="abac_ui_plain2", mobile="9970012222",
        )
        with self.assertRaises(PermissionDenied):
            create_abac_rule("orders_edit", plain, effect="allow",
                             conditions=[{"operator": "branch_match"}])

    def test_68_too_many_conditions_is_rejected(self):
        res = self.post_json("abac_rule_create", {
            "permission": "orders_edit",
            "conditions": [{"type": "preset", "preset": "owner"}] * 26,
        })
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.rules_for("orders_edit"), [])

    def test_69_test_endpoint_cannot_inject_arbitrary_resource_attributes(self):
        res = self.post_json("abac_test", {
            "permission": "orders_edit",
            "context": {"__class__": "x", "is_superuser": True, "amount": "10"},
        })
        self.assertEqual(res.status_code, 200)
        ctx = res.json()["context"]["record"]
        self.assertNotIn("__class__", ctx)
        self.assertNotIn("is_superuser", ctx)


# ===========================================================================
# 6. Visual serialisation contract (no JSON for humans)
# ===========================================================================
class AbacUiSerialisationTests(AbacUiTestBase):
    def test_70_describe_condition_is_human(self):
        from enterprise_control.abac_ui import describe_condition

        cases = [
            ({"operator": "object_owner"}, "Only records created / owned by me"),
            ({"operator": "branch_match"}, "My branch only"),
            ({"operator": "field_lte", "field": "amount", "value": 50000},
             "Amount ≤ ₹50,000"),
            ({"operator": "field_equals", "field": "status", "value": "pending"},
             "Status equals Pending"),
            ({"operator": "field_in", "field": "status", "value": ["pending", "paid"]},
             "Status is one of: Pending, Paid"),
            ({"operator": "user_field_equals_object_field",
              "user_field": "branch_id", "object_field": "branch_id"},
             "Branch equals My branch"),
            ({"operator": "time_between", "start": "2026-01-01", "end": "2026-12-31"},
             "Between 2026-01-01 and 2026-12-31"),
        ]
        for cond, expected in cases:
            self.assertEqual(describe_condition(cond), expected, cond)

        for token in ("field_", "object_owner", "branch_match", "user_field_"):
            self.assertNotIn(token, describe_condition(
                {"operator": "object_owner"}), "internal token leaked")

    def test_71_negation_is_visible(self):
        from enterprise_control.abac_ui import describe_condition

        self.assertTrue(describe_condition(
            {"operator": "field_equals", "field": "status", "value": "cancelled", "not": True}
        ).startswith("NOT ("))

    def test_72_catalog_only_offers_whitelisted_fields(self):
        """Every offered attribute must be resolvable by the evaluator."""
        from enterprise_control.abac_service import (
            _DEFAULT_RESOURCE_FIELDS,
            _DEFAULT_SELLER_FIELDS,
            _DEFAULT_USER_FIELDS,
            _get_extra_fields,
        )
        from enterprise_control.abac_ui import FIELD_CATALOG

        axes = {
            "user": _DEFAULT_USER_FIELDS | _get_extra_fields("ABAC_USER_FIELDS"),
            "seller": _DEFAULT_SELLER_FIELDS | _get_extra_fields("ABAC_SELLER_FIELDS"),
            "resource": _DEFAULT_RESOURCE_FIELDS | _get_extra_fields("ABAC_RESOURCE_FIELDS"),
        }
        for obj, spec in FIELD_CATALOG.items():
            allowed = axes[spec["axis"]]
            for attr in spec["attributes"]:
                self.assertIn(attr["value"], allowed,
                              f"{obj}.{attr['value']} is not resolvable by the evaluator")

    def test_73_catalog_uses_friendly_vocabulary_only(self):
        from enterprise_control.abac_ui import build_catalog_payload

        catalog = build_catalog_payload()
        blob = json.dumps(catalog)
        # Canonical evaluator tokens must never reach the browser.  (Attribute
        # `value` keys are the round-trip protocol the builder needs, so they are
        # checked separately, below, through their labels.)
        for token in ("field_equals", "field_lte", "field_contains", "object_owner",
                      "branch_match", "department_match",
                      "user_field_equals_object_field", "time_between", "created_at"):
            self.assertNotIn(token, blob, token)

        def _labels(node):
            if isinstance(node, dict):
                for key, val in node.items():
                    if key in ("label", "note", "summary", "condition_label", "help"):
                        yield str(val)
                    yield from _labels(val)
            elif isinstance(node, list):
                for item in node:
                    yield from _labels(item)

        for text in _labels(catalog):
            self.assertNotIn("_", text, f"raw identifier shown to the admin: {text!r}")

        labels = [o["label"] for o in catalog["objects"]]
        for expected in ("Order", "Invoice", "Customer", "Payment", "Product",
                         "User", "Company", "Branch"):
            self.assertIn(expected, labels)

    def test_74_visual_round_trip_is_stable(self):
        """visual -> canonical -> visual must be stable for every attribute."""
        from enterprise_control.abac_ui import (
            deserialize_condition,
            serialize_condition,
        )

        for attribute, kind, operator, value in (
            ("amount", "currency", "lte", "50000"),
            ("status", "choice", "equals", "pending"),
            ("branch_id", "branch", "equals", "7"),
            ("created_date", "date", "gte", "2026-01-01"),
            ("id", "number", "equals", "12"),
        ):
            visual = {"type": "compare", "object": "order", "attribute": attribute,
                      "operator": operator, "value": value}
            canonical = deserialize_condition(visual)
            back = serialize_condition(canonical)
            again = deserialize_condition(back)
            self.assertEqual(canonical, again, attribute)

    def test_75_unknown_stored_condition_degrades_without_leaking(self):
        from enterprise_control.abac_ui import serialize_condition

        visual = serialize_condition({"operator": "totally_unknown", "value": "x"})
        self.assertEqual(visual["type"], "opaque")
        self.assertNotIn("totally_unknown", json.dumps(visual))

    def test_76_abac_badges_cover_every_state(self):
        from enterprise_control.rbac_ui import build_rbac_ui_payload
        from enterprise_control.abac_ui import summarize_row_rules

        seller = getattr(self.member, "seller", None)
        # none
        self.assertEqual(summarize_row_rules([])["state"], "none")
        # restricted
        self.make_rule(permission="orders_edit")
        # deny
        self.make_rule(permission="orders_create", effect="deny")
        # disabled
        rule = self.make_rule(permission="orders_view")
        self.post_json("abac_rule_update", {"rule_id": rule.pk, "is_active": False})

        payload = build_rbac_ui_payload(self.member, seller=seller)
        by_key = {r["key"]: r for r in payload["rows"]}
        self.assertEqual(by_key["orders_edit"]["abac"]["state"], "restricted")
        self.assertEqual(by_key["orders_create"]["abac"]["state"], "deny")
        self.assertEqual(by_key["orders_view"]["abac"]["state"], "disabled")
        self.assertEqual(by_key["orders_delete"]["abac"]["state"], "none")

    def test_77_conditions_stay_empty_list_for_rbac_only_payload(self):
        from enterprise_control.rbac_ui import build_rbac_ui_payload

        payload = build_rbac_ui_payload(self.member, seller=getattr(self.member, "seller", None))
        for row in payload["rows"]:
            self.assertIn("conditions", row)
            self.assertEqual(row["conditions"], [])


# ===========================================================================
# 7. Regression — the Step 2B-B surface is untouched
# ===========================================================================
class AbacUiRegressionTests(AbacUiTestBase):
    def test_80_rbac_controls_still_work(self):
        res = self.post_json("rbac_permissions", {"key": "billing_view", "effect": "allow"})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])

        res = self.post_json("rbac_bulk", {"changes": [
            {"key": "billing_view", "effect": "deny"},
            {"key": "billing_create", "effect": "deny"},
        ]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["changed"], 2)

        res = self.post_json("rbac_reset", {"keys": ["billing_view", "billing_create"]})
        self.assertEqual(res.json()["changed"], 2)

    def test_81_role_assignment_still_works_alongside_abac(self):
        self.make_rule(permission="orders_edit")
        res = self.post_json("rbac_role", {"role": "supplier", "inherit_from_owner": True})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["overrides_preserved"])
        graph = UserPermissionGraph.objects.filter(user=self.member, is_active=True).first()
        self.assertIsNotNone(graph)
        self.assertEqual(graph.role.key, "supplier")

    def test_82_rendering_writes_nothing(self):
        self.make_rule(permission="orders_edit")
        before = [
            list(RoleTemplate.objects.values_list("id", "key", "is_active")),
            list(UserPermissionGraph.objects.values_list("id", "user_id", "role_id", "seller_id", "is_active")),
        ]
        self.client.get(self.edit_url())
        self.client.get(self.url("abac_payload"))
        self.client.get(self.url("abac_explain"), {"permission": "orders_edit"})
        after = [
            list(RoleTemplate.objects.values_list("id", "key", "is_active")),
            list(UserPermissionGraph.objects.values_list("id", "user_id", "role_id", "seller_id", "is_active")),
        ]
        self.assertEqual(before, after)
        self.assertEqual(len(self.rules_for("orders_edit")), 1)

    def test_83_legacy_access_tab_content_preserved(self):
        html = self.client.get(self.edit_url()).content.decode("utf-8")
        for marker in (
            'id="presetSelect"',
            'id="presetApply"',
            'id="permSearch"',
            'id="featureSearch"',
            "Features & Services",
            "READ ONLY — Step 2A",
            'id="rbacSearch"',
            'id="rbacFilter"',
            'id="rbacSelectAll"',
            'id="rbacCheckAllHead"',
            'id="rbacRoleSelect"',
            'id="rbacApplyRole"',
            'id="rbacSave"',
            'id="rbacDiscard"',
            'id="rbacRefresh"',
            'id="rbacDropAvailable"',
            'id="rbacDropAssigned"',
            'id="rbacWhyModal"',
            "rbac-plat-check",
            "rbac-why",
            "rbac-drag-handle",
            "const PRESETS = {",
        ):
            self.assertIn(marker, html, marker)

    def test_84_legacy_features_and_platform_areas_remain_distinct(self):
        html = self.client.get(self.edit_url()).content.decode("utf-8")
        self.assertIn("Permissions", html)
        self.assertIn("Features & Services", html)
        self.assertIn("Platform Access", html)
        # The three concepts stay separate: an ABAC rule is never rendered as a
        # feature toggle or a platform gate.
        self.assertNotIn("data-feature-abac", html)

    def test_85_scripts_live_inside_rendered_blocks(self):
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
        self.assertLess(source.index("{% block extra_js %}"), source.index("const PRESETS = {"))
        html = self.client.get(self.edit_url()).content.decode("utf-8")
        self.assertIn("rbac_abac_ui.js", html)
        self.assertIn("rbac_abac_ui.css", html)
        self.assertIn("rbacSave", html)
        self.assertIn("setEffect", html)

    def test_86_abac_script_asset_exists_on_disk(self):
        from pathlib import Path

        import billing

        base = Path(billing.__file__).resolve().parent / "static" / "billing"
        self.assertTrue((base / "js" / "rbac_abac_ui.js").exists())
        self.assertTrue((base / "css" / "rbac_abac_ui.css").exists())
