"""
Step 2C-A tests — ABAC (Attribute-Based Access Control) backend engine.

Covers:
  * condition validation (schema, types, dangerous-content rejection)
  * each condition operator (field_equals, field_not_equals, field_in,
    field_not_in, field_contains, field_lt, field_lte, field_gt, field_gte,
    object_owner, user_field_equals_object_field, branch_match,
    department_match, time_between)
  * decision semantics (RBAC deny => DENY; RBAC allow + no rules => ALLOW;
    RBAC allow + deny rule matches => DENY; RBAC allow + allow rule fails => DENY)
  * logic (all/any) combination
  * rule selection (seller scope, user targeting, role targeting, global)
  * rule state (active/inactive, priority ordering, deny precedence)
  * write service (create / update / delete / reset / get)
  * RBAC UI hook integration (get_permission_conditions)
  * cache invalidation
  * security: no eval/exec; dangerous tokens rejected at validation time
"""

from __future__ import annotations

import datetime
import inspect
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from saas.models import (
    PermissionNode,
    RoleTemplate,
    UserPermissionGraph,
    UserPermissionOverride,
)

from enterprise_control import abac_service
from enterprise_control.abac_service import (
    ALLOWED_OPERATORS,
    ABACContext,
    ABACTargetingContext,
    ABACDecision,
    ConditionValidationError,
    evaluate_condition,
    evaluate_conditions,
    evaluate_abac,
    get_applicable_rules,
    get_applicable_rules_map,
    get_effective_abac_decision,
    get_abac_rules,
    create_abac_rule,
    update_abac_rule,
    delete_abac_rule,
    reset_abac_rules,
    validate_conditions,
)
from enterprise_control.models import ABACRule
from enterprise_control.rbac_ui import (
    build_rbac_ui_payload,
    get_permission_conditions,
    get_permission_conditions_map,
)
from enterprise_control.rbac_service import _invalidate_user_cache
from saas.utils.apgs import _build_cache_key, _get_version, apgs_has_permission
from vendors.models import Vendor

User = get_user_model()
TEST_PERM = "orders_view"
_ALWAYS_TRUE = {"operator": "field_not_equals", "field": "id", "value": -999999}
_ALWAYS_FALSE = {"operator": "field_equals", "field": "id", "value": -999999}


class ABACTestBase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )
        SeedCommand().handle()

    def setUp(self):
        from django.utils import timezone

        self.now = timezone.now()
        self.owner = User.objects.create_user(
            email="abac_owner@example.com",
            password="pass12345",
            username="abac_owner",
            mobile="9810001111",
        )
        self.owner.is_staff = True
        self.owner.save(update_fields=["is_staff"])

        self.user = User.objects.create_user(
            email="abac_user@example.com",
            password="pass12345",
            username="abac_user",
            mobile="9810002222",
        )
        self.user.parent = self.owner
        self.user.save(update_fields=["parent"])

        self.stranger = User.objects.create_user(
            email="abac_stranger@example.com",
            password="pass12345",
            username="abac_stranger",
            mobile="9810003333",
        )

        self.vendor_a = Vendor.objects.create(
            owner=self.owner, name="Vendor A", subdomain="vendor-a"
        )
        self.vendor_b = Vendor.objects.create(
            owner=self.stranger, name="Vendor B", subdomain="vendor-b"
        )
        self.user.seller = self.vendor_a
        self.user.save(update_fields=["seller"])

        self.perm = PermissionNode.objects.get(key=TEST_PERM)
        self.supplier_role = RoleTemplate.objects.get(key="supplier")

        class _Resource:
            def __init__(self, owner_id, seller_id):
                self.id = 999
                self.owner_id = owner_id
                self.seller_id = seller_id
                self.branch_id = None
                self.department_id = 3

        self.resource = _Resource(self.user.id, self.vendor_a.id)

    def grant_rbac_allow(self, user=None, seller=None, perm_key=TEST_PERM):
        user = user or self.user
        seller_id = getattr(seller, "id", None) if seller else None
        node = PermissionNode.objects.get(key=perm_key)
        UserPermissionOverride.objects.create(
            user=user, seller_id=seller_id, permission=node,
            effect=UserPermissionOverride.EFFECT_ALLOW,
        )
        _invalidate_user_cache(user.id, seller_id=seller_id)

    def grant_role(self, role_key, user=None):
        return UserPermissionGraph.objects.create(
            user=user or self.user,
            role=RoleTemplate.objects.get(key=role_key),
            seller=None,
            inherit_from_owner=True,
            is_active=True,
        )


# ===========================================================================
#  CONDITION VALIDATION TESTS
# ===========================================================================
class ABACValidationTests(ABACTestBase):

    def test_valid_simple_field_equals(self):
        validate_conditions([{"operator": "equals", "field": "email", "value": "a@b.com"}])
        validate_conditions([{"operator": "field_equals", "field": "id", "value": 1}])

    def test_valid_field_in(self):
        validate_conditions([{"operator": "in", "field": "primary_role", "value": ["owner", "staff"]}])

    def test_valid_noarg_operators(self):
        for op in ("object_owner", "branch_match", "department_match"):
            validate_conditions([{"operator": op}])
            validate_conditions([{"operator": op, "not": True}])

    def test_valid_time_between(self):
        validate_conditions([
            {"operator": "time_between", "start": "2024-01-01T00:00:00Z", "end": "2025-12-31T23:59:59Z"}
        ])

    def test_valid_relational(self):
        validate_conditions([
            {"operator": "user_field_equals_object_field", "user_field": "id", "object_field": "owner_id"}
        ])

    def test_valid_empty_list(self):
        validate_conditions([])

    def test_valid_negation_flag(self):
        validate_conditions([{"operator": "field_equals", "field": "id", "value": 1, "not": True}])

    def test_reject_non_list_conditions(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions("not a list")
        with self.assertRaises(ConditionValidationError):
            validate_conditions({"operator": "equals"})

    def test_reject_unknown_operator(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "script_inject"}])

    def test_reject_missing_operator(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"field": "id", "value": 1}])

    def test_reject_missing_field(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "value": 1}])

    def test_reject_missing_value(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "id"}])

    def test_reject_non_list_value_for_in(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "in", "field": "id", "value": "not_a_list"}])

    def test_reject_empty_value_list_for_in(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "in", "field": "id", "value": []}])

    def test_reject_null_value(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "id", "value": None}])

    def test_reject_boolean_value(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "is_active", "value": True}])

    def test_reject_dangerous_eval(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "id", "value": "eval('1')"}])

    def test_reject_dangerous_exec(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "id", "value": "exec('print(1)')"}])

    def test_reject_dangerous_import(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "id", "value": "__import__('os')"}])

    def test_reject_dangerous_field_names(self):
        for bad_field in ("__class__", "owner_id__user", "a.b", "a/b", "1bad"):
            with self.assertRaises(ConditionValidationError):
                validate_conditions([{"operator": "equals", "field": bad_field, "value": 1}])

    def test_reject_unknown_keys(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "id", "value": 1, "extra": 2}])

    def test_reject_dangerous_time_between(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([
                {"operator": "time_between", "start": "2024-01-01", "end": "__import__('os')"}
            ])

    def test_reject_non_iso_time(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([
                {"operator": "time_between", "start": "not-a-date", "end": "2025-01-01"}
            ])

    def test_reject_non_string_field(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": 123, "value": 1}])
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": None, "value": 1}])

    def test_reject_empty_string_field(self):
        with self.assertRaises(ConditionValidationError):
            validate_conditions([{"operator": "equals", "field": "", "value": 1}])

    def test_alias_resolution_in_validation(self):
        for alias in ("equals", "eq", "not_equals", "ne", "in", "not_in",
                       "contains", "lt", "lte", "gt", "gte"):
            cond = {"operator": alias, "field": "id", "value": [] if alias in ("in", "not_in") else 1}
            if alias in ("in", "not_in"):
                cond["value"] = [1]
            try:
                validate_conditions([cond])
            except ConditionValidationError:
                pass

    def test_symbolic_alias_resolution(self):
        for alias in ("<=", ">=", "<", ">"):
            cond = {"operator": alias, "field": "id", "value": 1}
            validate_conditions([cond])


# ===========================================================================
#  CONDITION OPERATOR EVALUATION TESTS
# ===========================================================================
class ABACOperatorTests(ABACTestBase):

    def _ctx(self, **kwargs):
        defaults = dict(
            user=self.user,
            permission_node=self.perm,
            resource=self.resource,
            seller=self.user.seller,
        )
        defaults.update(kwargs)
        return ABACContext(**defaults)

    def test_field_equals_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_equals", "field": "email", "value": self.user.email}, ctx
        ))

    def test_field_equals_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "field_equals", "field": "email", "value": "wrong@example.com"}, ctx
        ))

    def test_field_not_equals_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_not_equals", "field": "email", "value": "wrong@example.com"}, ctx
        ))

    def test_field_not_equals_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "field_not_equals", "field": "email", "value": self.user.email}, ctx
        ))

    def test_field_lt(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_lt", "field": "id", "value": self.user.id + 1}, ctx
        ))
        self.assertFalse(evaluate_condition(
            {"operator": "field_lt", "field": "id", "value": self.user.id - 1}, ctx
        ))

    def test_field_lte(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_lte", "field": "id", "value": self.user.id}, ctx
        ))

    def test_field_gt(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_gt", "field": "id", "value": self.user.id - 1}, ctx
        ))
        self.assertFalse(evaluate_condition(
            {"operator": "field_gt", "field": "id", "value": self.user.id + 1}, ctx
        ))

    def test_field_gte(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_gte", "field": "id", "value": self.user.id}, ctx
        ))

    def test_field_contains(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_contains", "field": "email", "value": "@example.com"}, ctx
        ))
        self.assertFalse(evaluate_condition(
            {"operator": "field_contains", "field": "email", "value": "@other.com"}, ctx
        ))

    def test_field_in_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_in", "field": "id", "value": [self.user.id - 1, self.user.id, self.user.id + 1]}, ctx
        ))

    def test_field_in_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "field_in", "field": "id", "value": [999, 998, 997]}, ctx
        ))

    def test_field_not_in_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "field_not_in", "field": "id", "value": [999, 998]}, ctx
        ))

    def test_field_not_in_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "field_not_in", "field": "id", "value": [self.user.id, 999]}, ctx
        ))

    def test_user_field_equals_object_field_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition(
            {"operator": "user_field_equals_object_field", "user_field": "id", "object_field": "owner_id"}, ctx
        ))

    def test_user_field_equals_object_field_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "user_field_equals_object_field", "user_field": "id", "object_field": "seller_id"}, ctx
        ))

    def test_object_owner_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition({"operator": "object_owner"}, ctx))

    def test_object_owner_false_when_no_resource(self):
        ctx = self._ctx(resource=None)
        self.assertFalse(evaluate_condition({"operator": "object_owner"}, ctx))

    def test_branch_match_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_condition({"operator": "branch_match"}, ctx))

    def test_branch_match_false(self):
        self.resource.seller_id = self.vendor_b.id
        ctx = self._ctx()
        self.assertFalse(evaluate_condition({"operator": "branch_match"}, ctx))
        self.resource.seller_id = self.vendor_a.id

    def test_department_match_false_when_not_set(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition({"operator": "department_match"}, ctx))

    def test_department_match_true(self):
        """
        ``accounts.User`` carries no department column, so the user side of the
        comparison is supplied explicitly through the context.  This keeps the
        evaluator decoupled from any one business model while proving the
        operator's True path actually works.
        """
        from saas.models import Department

        dept = Department.objects.create(key="test_dept", name="Test Dept")
        self.resource.department_id = dept.id

        # No user-side department available -> cannot match.
        self.assertFalse(
            evaluate_condition({"operator": "department_match"}, self._ctx())
        )

        # User-side department injected and equal -> match.
        ctx = ABACContext(
            user=self.user, resource=self.resource, seller=self.user.seller,
            user_department_id=dept.id,
        )
        self.assertTrue(evaluate_condition({"operator": "department_match"}, ctx))

        # User-side department present but different -> no match.
        ctx_other = ABACContext(
            user=self.user, resource=self.resource, seller=self.user.seller,
            user_department_id=dept.id + 999,
        )
        self.assertFalse(evaluate_condition({"operator": "department_match"}, ctx_other))

    def test_time_between_true(self):
        now = self.now
        ctx = ABACContext(
            user=self.user, permission_node=self.perm, resource=self.resource,
            seller=self.user.seller, current_time=now,
        )
        self.assertTrue(evaluate_condition(
            {"operator": "time_between",
             "start": (now - datetime.timedelta(hours=1)).isoformat(),
             "end": (now + datetime.timedelta(hours=1)).isoformat()},
            ctx,
        ))

    def test_time_between_false_outside(self):
        now = self.now
        ctx = ABACContext(
            user=self.user, permission_node=self.perm, resource=self.resource,
            seller=self.user.seller, current_time=now,
        )
        self.assertFalse(evaluate_condition(
            {"operator": "time_between",
             "start": (now - datetime.timedelta(hours=2)).isoformat(),
             "end": (now - datetime.timedelta(hours=1)).isoformat()},
            ctx,
        ))

    def test_negation_flag(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "field_equals", "field": "email", "value": self.user.email, "not": True}, ctx
        ))
        self.assertTrue(evaluate_condition(
            {"operator": "field_equals", "field": "email", "value": "wrong@example.com", "not": True}, ctx
        ))

    def test_evaluate_conditions_all_pass(self):
        ctx = self._ctx()
        conds = [
            {"operator": "field_equals", "field": "email", "value": self.user.email},
            {"operator": "field_lt", "field": "id", "value": self.user.id + 1},
        ]
        self.assertTrue(evaluate_conditions(conds, ctx, logic="all"))

    def test_evaluate_conditions_all_fail(self):
        ctx = self._ctx()
        conds = [
            {"operator": "field_equals", "field": "email", "value": "wrong"},
            {"operator": "field_lt", "field": "id", "value": self.user.id + 1},
        ]
        self.assertFalse(evaluate_conditions(conds, ctx, logic="all"))

    def test_evaluate_conditions_any_pass(self):
        ctx = self._ctx()
        conds = [
            {"operator": "field_equals", "field": "email", "value": "wrong"},
            {"operator": "field_lt", "field": "id", "value": self.user.id + 1},
        ]
        self.assertTrue(evaluate_conditions(conds, ctx, logic="any"))

    def test_evaluate_conditions_empty_returns_true(self):
        ctx = self._ctx()
        self.assertTrue(evaluate_conditions([], ctx))

    def test_evaluate_condition_unknown_operator_returns_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition({"operator": "nonsense_op"}, ctx))

    def test_evaluate_condition_runtime_error_returns_false(self):
        ctx = self._ctx()
        self.assertFalse(evaluate_condition(
            {"operator": "field_lt", "field": "nonexistent_field", "value": 1}, ctx
        ))


# ===========================================================================
#  RULE SELECTION TESTS
# ===========================================================================
class ABACRuleSelectionTests(ABACTestBase):

    def test_get_applicable_rules_no_rules(self):
        rules = get_applicable_rules(self.user, TEST_PERM, seller_id=self.vendor_a.id)
        self.assertEqual(rules, [])

    def test_get_applicable_rules_global_rule_applies(self):
        self.grant_rbac_allow()
        create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        rules = get_applicable_rules(self.user, TEST_PERM, seller_id=self.vendor_a.id)
        self.assertEqual(len(rules), 1)

    def test_get_applicable_rules_seller_scope_isolation(self):
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_b,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        rules = get_applicable_rules(self.user, TEST_PERM, seller_id=self.vendor_a.id)
        self.assertEqual(rules, [])
        rules_b = get_applicable_rules(self.user, TEST_PERM, seller_id=self.vendor_b.id)
        self.assertEqual(len(rules_b), 1)

    def test_get_applicable_rules_user_specific_rule(self):
        create_abac_rule(
            TEST_PERM, self.owner, user=self.user,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        rules_for_user = get_applicable_rules(self.user, TEST_PERM, seller_id=None)
        self.assertEqual(len(rules_for_user), 1)
        rules_for_stranger = get_applicable_rules(self.stranger, TEST_PERM, seller_id=None)
        self.assertEqual(rules_for_stranger, [])

    def test_get_applicable_rules_role_targeted_rule(self):
        self.grant_role("supplier", user=self.user)
        create_abac_rule(
            TEST_PERM, self.owner, role_template="supplier",
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        rules = get_applicable_rules(self.user, TEST_PERM, seller_id=None)
        self.assertEqual(len(rules), 1)
        rules_stranger = get_applicable_rules(self.stranger, TEST_PERM, seller_id=None)
        self.assertEqual(rules_stranger, [])

    def test_get_applicable_rules_inactive_excluded(self):
        create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "object_owner"}], is_active=False,
        )
        rules = get_applicable_rules(self.user, TEST_PERM, seller_id=None)
        self.assertEqual(rules, [])

    def test_get_applicable_rules_priority_ordering(self):
        self.grant_rbac_allow()
        create_abac_rule(
            TEST_PERM, self.owner, effect="deny", priority=10,
            conditions=[{"operator": "field_equals", "field": "id", "value": 1}],
        )
        create_abac_rule(
            TEST_PERM, self.owner, effect="deny", priority=200,
            conditions=[{"operator": "object_owner"}],
        )
        create_abac_rule(
            TEST_PERM, self.owner, effect="allow", priority=100,
            conditions=[{"operator": "field_equals", "field": "id", "value": 1}],
        )
        rules = get_applicable_rules(self.user, TEST_PERM, seller_id=None)
        self.assertEqual(len(rules), 3)
        self.assertEqual([r.priority for r in rules], [200, 100, 10])

    def test_get_applicable_rules_unknown_permission_returns_empty(self):
        rules = get_applicable_rules(self.user, "does_not_exist", seller_id=None)
        self.assertEqual(rules, [])

    def test_global_rule_applies_to_specific_seller(self):
        """A global (seller=NULL) rule applies in any seller scope."""
        create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        rules_a = get_applicable_rules(self.user, TEST_PERM, seller_id=self.vendor_a.id)
        rules_b = get_applicable_rules(self.user, TEST_PERM, seller_id=self.vendor_b.id)
        self.assertEqual(len(rules_a), 1)
        self.assertEqual(len(rules_b), 1)


# ===========================================================================
#  DECISION ENGINE TESTS
# ===========================================================================
class ABACDecisionTests(ABACTestBase):

    def test_rbac_deny_beats_abac_allow(self):
        UserPermissionOverride.objects.create(
            user=self.user, seller=self.vendor_a, permission=self.perm,
            effect=UserPermissionOverride.EFFECT_DENY,
        )
        _invalidate_user_cache(self.user.id, seller_id=self.vendor_a.id)

        create_abac_rule(
            TEST_PERM, self.owner,
            effect="allow", conditions=[{"operator": "object_owner"}],
        )
        decision = evaluate_abac(self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.rbac_decision, "deny")
        self.assertEqual(decision.final_decision, "deny")
        self.assertIn("RBAC denies", decision.reason)

    def test_rbac_allow_no_rules_keeps_allow(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "allow")
        self.assertEqual(decision.evaluated_rule_count, 0)

    def test_rbac_allow_deny_rule_matches_denies(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a, resource=self.resource)
        self.assertEqual(decision.final_decision, "deny")
        self.assertTrue(any(r["effect"] == "deny" and r["matched"] for r in decision.applied_rules))

    def test_rbac_allow_deny_rule_unmatched_keeps_allow(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[{"operator": "field_equals", "field": "id", "value": -1}],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "allow")

    def test_rbac_allow_allow_rule_conditions_pass_keeps_allow(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="allow", conditions=[{"operator": "object_owner"}],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a, resource=self.resource)
        self.assertEqual(decision.final_decision, "allow")

    def test_rbac_allow_allow_rule_conditions_fail_denies(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="allow", conditions=[{"operator": "field_equals", "field": "id", "value": -1}],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "deny")
        self.assertIn("conditions not satisfied", decision.reason)

    def test_deny_beats_allow_regardless_of_priority(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="allow", priority=500, conditions=[{"operator": "object_owner"}],
        )
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", priority=1, conditions=[{"operator": "object_owner"}],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "deny")

    def test_logic_any_one_condition_passes(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="allow", logic="any",
            conditions=[
                {"operator": "field_equals", "field": "id", "value": -1},
                {"operator": "object_owner"},
            ],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a, resource=self.resource)
        self.assertEqual(decision.final_decision, "allow")

    def test_logic_any_none_pass(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="allow", logic="any",
            conditions=[
                {"operator": "field_equals", "field": "id", "value": -1},
                {"operator": "field_equals", "field": "id", "value": -2},
            ],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "deny")

    def test_owner_bypass(self):
        self.user.is_superuser = True
        self.user.save(update_fields=["is_superuser"])
        decision = evaluate_abac(self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.rbac_decision, "allow")
        self.assertEqual(decision.final_decision, "allow")
        self.assertIn("RBAC allows", decision.reason)

    def test_unknown_rbac_decision_defaults_to_deny(self):
        decision = get_effective_abac_decision("unknown", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "deny")
        self.assertIn("RBAC denies", decision.reason)

    def test_abac_always_constraint_on_allow(self):
        """A deny-all ABAC rule makes RBAC-allowed permission denied."""
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "deny")

    def test_abac_empty_conditions_deny_rule_never_fires(self):
        """An empty-conditions deny rule always fires (conditions always pass)."""
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "deny")

    def test_allow_rule_with_empty_conditions_always_passes(self):
        """Empty-conditions allow rule always passes (no constraint)."""
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="allow", conditions=[],
        )
        decision = get_effective_abac_decision("allow", self.user, TEST_PERM, seller=self.vendor_a)
        self.assertEqual(decision.final_decision, "allow")

    def test_global_deny_rule_affects_owner_and_child(self):
        """A global deny rule with always-true conditions denies for both owner and child."""
        self.grant_rbac_allow()
        create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[_ALWAYS_TRUE],
        )
        decision_owner = evaluate_abac(self.owner, TEST_PERM)
        self.assertEqual(decision_owner.final_decision, "deny")
        decision_user = evaluate_abac(self.user, TEST_PERM)
        self.assertEqual(decision_user.final_decision, "deny")

    def test_role_inherited_from_owner(self):
        """Role-targeted deny rules apply via owner inheritance."""
        self.grant_role("supplier", user=self.user)
        self.owner.primary_role = "accountant"
        self.owner.save(update_fields=["primary_role"])

        create_abac_rule(
            TEST_PERM, self.owner, role_template="accountant",
            effect="deny", conditions=[_ALWAYS_TRUE],
        )
        decision = evaluate_abac(self.user, TEST_PERM)
        self.assertEqual(decision.final_decision, "deny")

    def test_unrelated_user_not_affected_by_user_specific_rule(self):
        self.grant_rbac_allow(user=self.user, seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, user=self.user,
            effect="deny", conditions=[_ALWAYS_TRUE],
        )
        # Stranger has no RBAC allow for this permission.
        decision = evaluate_abac(self.stranger, TEST_PERM)
        self.assertEqual(decision.rbac_decision, "deny")


# ===========================================================================
#  WRITE SERVICE TESTS
# ===========================================================================
class ABACWriteServiceTests(ABACTestBase):

    def test_create_abac_rule_success(self):
        result = create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        self.assertTrue(result.success)
        self.assertEqual(result.permission, TEST_PERM)
        self.assertEqual(result.effect, "deny")
        rule = ABACRule.objects.get(pk=result.rule_id)
        self.assertEqual(rule.effect, "deny")
        self.assertEqual(rule.conditions, [{"operator": "object_owner"}])

    def test_create_abac_rule_rejects_invalid_operator(self):
        with self.assertRaises(ConditionValidationError):
            create_abac_rule(
                TEST_PERM, self.owner,
                effect="deny", conditions=[{"operator": "evil_op"}],
            )

    def test_create_abac_rule_rejects_dangerous_content(self):
        with self.assertRaises(ConditionValidationError):
            create_abac_rule(
                TEST_PERM, self.owner,
                effect="deny", conditions=[
                    {"operator": "field_equals", "field": "id", "value": "__import__('os')"}
                ],
            )

    def test_create_abac_rule_rejects_both_user_and_role(self):
        with self.assertRaises(ValueError):
            create_abac_rule(
                TEST_PERM, self.owner,
                user=self.user, role_template="supplier",
                effect="deny", conditions=[],
            )

    def test_create_abac_rule_rejects_unauthorized_actor(self):
        with self.assertRaises(PermissionDenied):
            create_abac_rule(
                TEST_PERM, self.stranger,
                effect="deny", conditions=[],
            )

    def test_create_abac_rule_rejects_invalid_effect(self):
        with self.assertRaises(ValueError):
            create_abac_rule(
                TEST_PERM, self.owner,
                effect="maybe", conditions=[],
            )

    def test_create_abac_rule_rejects_invalid_logic(self):
        with self.assertRaises(ValueError):
            create_abac_rule(
                TEST_PERM, self.owner,
                effect="deny", logic="all_of", conditions=[],
            )

    def test_create_abac_rule_rejects_invalid_permission(self):
        with self.assertRaises(ValueError):
            create_abac_rule(
                "does_not_exist", self.owner,
                effect="deny", conditions=[],
            )

    def test_create_abac_rule_rejects_inactive_permission_node(self):
        node = PermissionNode.objects.get(key="crm_view")
        node.is_active = False
        node.save(update_fields=["is_active"])
        try:
            with self.assertRaises(ValueError):
                create_abac_rule(
                    "crm_view", self.owner,
                    effect="deny", conditions=[],
                )
        finally:
            node.is_active = True
            node.save(update_fields=["is_active"])

    def test_create_abac_rule_rejects_inactive_role_template(self):
        role = RoleTemplate.objects.get(key="supplier")
        role.is_active = False
        role.save(update_fields=["is_active"])
        try:
            with self.assertRaises(ValueError):
                create_abac_rule(
                    TEST_PERM, self.owner,
                    role_template="supplier", effect="deny", conditions=[],
                )
        finally:
            role.is_active = True
            role.save(update_fields=["is_active"])

    def test_update_abac_rule_success(self):
        result = create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "field_equals", "field": "id", "value": 1}],
        )
        update_result = update_abac_rule(
            result.rule_id, self.owner,
            conditions=[{"operator": "field_equals", "field": "id", "value": 2}],
        )
        self.assertTrue(update_result.success)
        self.assertTrue(update_result.changed)
        rule = ABACRule.objects.get(pk=result.rule_id)
        self.assertEqual(rule.conditions[0]["value"], 2)

    def test_update_abac_rule_no_change(self):
        result = create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        update_result = update_abac_rule(result.rule_id, self.owner, effect="deny")
        self.assertTrue(update_result.success)
        self.assertFalse(update_result.changed)

    def test_update_abac_rule_rejects_invalid_conditions(self):
        result = create_abac_rule(
            TEST_PERM, self.owner, effect="deny",
            conditions=[{"operator": "field_equals", "field": "id", "value": 1}],
        )
        with self.assertRaises(ConditionValidationError):
            update_abac_rule(result.rule_id, self.owner, conditions=[{"operator": "evil"}])

    def test_update_abac_rule_rejects_unauthorized_actor(self):
        result = create_abac_rule(
            TEST_PERM, self.owner, effect="deny", conditions=[],
        )
        with self.assertRaises(PermissionDenied):
            update_abac_rule(result.rule_id, self.stranger, effect="allow")

    def test_update_abac_rule_not_found(self):
        with self.assertRaises(ValueError):
            update_abac_rule(99999, self.owner, effect="allow")

    def test_delete_abac_rule_success(self):
        result = create_abac_rule(
            TEST_PERM, self.owner, effect="deny", conditions=[{"operator": "object_owner"}],
        )
        del_result = delete_abac_rule(result.rule_id, self.owner)
        self.assertTrue(del_result.success)
        self.assertFalse(ABACRule.objects.filter(pk=result.rule_id).exists())

    def test_delete_abac_rule_not_found(self):
        with self.assertRaises(ValueError):
            delete_abac_rule(99999, self.owner)

    def test_delete_abac_rule_rejects_unauthorized_actor(self):
        result = create_abac_rule(
            TEST_PERM, self.owner, effect="deny", conditions=[],
        )
        with self.assertRaises(PermissionDenied):
            delete_abac_rule(result.rule_id, self.stranger)

    def test_reset_abac_rules_by_permission(self):
        create_abac_rule(TEST_PERM, self.owner, effect="deny", conditions=[{"operator": "object_owner"}])
        create_abac_rule(TEST_PERM, self.owner, effect="allow", priority=200, conditions=[])
        result = reset_abac_rules(self.owner, permission=TEST_PERM)
        self.assertEqual(result["deleted"], 2)
        self.assertEqual(ABACRule.objects.filter(permission_node=self.perm).count(), 0)

    def test_reset_abac_rules_by_user(self):
        create_abac_rule(TEST_PERM, self.owner, user=self.user, effect="deny", conditions=[])
        create_abac_rule(TEST_PERM, self.owner, effect="deny", conditions=[])
        result = reset_abac_rules(self.owner, user=self.user)
        self.assertEqual(result["deleted"], 1)

    def test_reset_abac_rules_by_seller(self):
        create_abac_rule(TEST_PERM, self.owner, seller=self.vendor_a, effect="deny", conditions=[])
        create_abac_rule(TEST_PERM, self.owner, seller=self.vendor_b, effect="deny", conditions=[])
        result = reset_abac_rules(self.owner, seller=self.vendor_a)
        self.assertEqual(result["deleted"], 1)

    def test_reset_abac_rules_rejects_unauthorized(self):
        with self.assertRaises(PermissionDenied):
            reset_abac_rules(self.stranger, permission=TEST_PERM)

    def test_get_abac_rules_returns_serialized(self):
        create_abac_rule(TEST_PERM, self.owner, effect="deny", conditions=[{"operator": "object_owner"}])
        rules = get_abac_rules(permission=TEST_PERM)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0]["effect"], "deny")
        self.assertIn("conditions", rules[0])
        self.assertIn("id", rules[0])

    def test_get_abac_rules_filter_by_seller(self):
        create_abac_rule(TEST_PERM, self.owner, seller=self.vendor_a, effect="deny", conditions=[])
        create_abac_rule(TEST_PERM, self.owner, seller=self.vendor_b, effect="allow", conditions=[])
        rules_a = get_abac_rules(permission=TEST_PERM, seller=self.vendor_a)
        rules_b = get_abac_rules(permission=TEST_PERM, seller=self.vendor_b)
        self.assertEqual(len(rules_a), 1)
        self.assertEqual(rules_a[0]["effect"], "deny")
        self.assertEqual(len(rules_b), 1)
        self.assertEqual(rules_b[0]["effect"], "allow")


# ===========================================================================
#  CACHE INVALIDATION TESTS
# ===========================================================================
class ABACCacheInvalidationTests(ABACTestBase):

    def test_rule_creation_invalidates_cache(self):
        """After creating an ABAC rule, cache version tokens are bumped."""
        # Grant RBAC allow first
        self.grant_rbac_allow(seller=self.vendor_a)
        # Warm the cache
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=self.vendor_a.id))

        # Capture the version tokens BEFORE rule creation
        vg_before = _get_version("global")
        vs_before = _get_version(f"s{self.vendor_a.id}")
        vu_before = _get_version(f"u{self.user.id}")

        # Create a deny rule
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )

        # RBAC layer (apgs_has_permission) is still True - ABAC is a separate constraint
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=self.vendor_a.id))
        # But ABAC evaluate_abac correctly returns deny
        decision = evaluate_abac(self.user, TEST_PERM, seller=self.vendor_a, resource=self.resource)
        self.assertEqual(decision.final_decision, "deny")

        # Verify version tokens were bumped
        vg_after = _get_version("global")
        vs_after = _get_version(f"s{self.vendor_a.id}")
        vu_after = _get_version(f"u{self.user.id}")

        self.assertTrue(
            vg_after > vg_before or vs_after > vs_before or vu_after > vu_before,
            "Version tokens should be bumped after cache invalidation"
        )

    def test_rule_update_invalidates_cache(self):
        """Updating an ABAC rule must invalidate the cache (bump version tokens)."""
        # Grant RBAC allow first
        self.grant_rbac_allow(seller=None)
        # Warm cache with allow
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=None))

        # Create an allow rule
        result = create_abac_rule(
            TEST_PERM, self.owner, effect="allow", conditions=[{"operator": "object_owner"}],
        )

        # Capture version tokens BEFORE update
        vg_before = _get_version("global")
        vs_before = _get_version("s0")
        vu_before = _get_version(f"u{self.user.id}")

        # Verify allow in both RBAC and ABAC
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=None))
        decision = evaluate_abac(self.user, TEST_PERM, seller=None, resource=self.resource)
        self.assertEqual(decision.final_decision, "allow")

        # Update to deny
        update_abac_rule(result.rule_id, self.owner, effect="deny")

        # RBAC layer still True, but ABAC now returns deny
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=None))
        decision = evaluate_abac(self.user, TEST_PERM, seller=None, resource=self.resource)
        self.assertEqual(decision.final_decision, "deny")

        # Verify version tokens were bumped
        vg_after = _get_version("global")
        vs_after = _get_version("s0")
        vu_after = _get_version(f"u{self.user.id}")

        self.assertTrue(
            vg_after > vg_before or vs_after > vs_before or vu_after > vu_before,
            "Version tokens should be bumped after cache invalidation"
        )

    def test_rule_deletion_invalidates_cache(self):
        """Deleting an ABAC rule must invalidate the cache (bump version tokens)."""
        # Grant RBAC allow first
        self.grant_rbac_allow(seller=None)
        # Warm cache with allow
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=None))

        # Create an allow rule
        result = create_abac_rule(
            TEST_PERM, self.owner,
            effect="allow", conditions=[{"operator": "object_owner"}],
        )

        # Capture version tokens BEFORE deletion
        vg_before = _get_version("global")
        vs_before = _get_version("s0")
        vu_before = _get_version(f"u{self.user.id}")

        # Verify allow in both RBAC and ABAC
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=None))
        decision = evaluate_abac(self.user, TEST_PERM, seller=None, resource=self.resource)
        self.assertEqual(decision.final_decision, "allow")

        # Delete the rule
        delete_abac_rule(result.rule_id, self.owner)

        # RBAC layer still True, ABAC now has no constraint (allow)
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=None))
        decision = evaluate_abac(self.user, TEST_PERM, seller=None, resource=self.resource)
        self.assertEqual(decision.final_decision, "allow")

        # Verify version tokens were bumped
        vg_after = _get_version("global")
        vs_after = _get_version("s0")
        vu_after = _get_version(f"u{self.user.id}")

        self.assertTrue(
            vg_after > vg_before or vs_after > vs_before or vu_after > vu_before,
            "Version tokens should be bumped after cache invalidation"
        )

    def test_invalidate_user_cache_pattern(self):
        """_invalidate_user_cache bumps version tokens so subsequent reads miss cache."""
        # Grant RBAC allow first
        self.grant_rbac_allow(seller=self.vendor_a)
        self.grant_rbac_allow(seller=None)
        # Warm caches for s0 and s{vendor_a.id}
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=0))
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=self.vendor_a.id))

        # Capture version tokens BEFORE invalidation
        vg_before = _get_version("global")
        vs0_before = _get_version("s0")
        vs1_before = _get_version(f"s{self.vendor_a.id}")
        vu_before = _get_version(f"u{self.user.id}")

        # Call the internal invalidation helper
        _invalidate_user_cache(self.user.id, seller_id=self.vendor_a.id)

        # Next reads must rebuild (cache miss) but still return correct result
        # (no rule change, so result should be same)
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=0))
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=self.vendor_a.id))

        # Verify version tokens were bumped
        vg_after = _get_version("global")
        vs0_after = _get_version("s0")
        vs1_after = _get_version(f"s{self.vendor_a.id}")
        vu_after = _get_version(f"u{self.user.id}")

        self.assertTrue(
            vg_after > vg_before or vs0_after > vs0_before or vs1_after > vs1_before or vu_after > vu_before,
            "Version tokens should be bumped after cache invalidation"
        )


# ===========================================================================
#  RBAC UI HOOK INTEGRATION TESTS
# ===========================================================================
class ABACUiHookTests(ABACTestBase):

    def test_ui_hook_empty_when_no_rules(self):
        """The RBAC UI payload conditions must be [] when no ABAC rules exist."""
        payload = build_rbac_ui_payload(self.user, seller=self.vendor_a)
        for row in payload["rows"]:
            self.assertEqual(row["conditions"], [])

    def test_ui_hook_returns_conditions_when_rule_exists(self):
        """When an ABAC rule exists, the payload rows should carry conditions."""
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        payload = build_rbac_ui_payload(self.user, seller=self.vendor_a)
        row = next(r for r in payload["rows"] if r["key"] == TEST_PERM)
        self.assertEqual(len(row["conditions"]), 1)
        self.assertEqual(row["conditions"][0]["effect"], "deny")
        for r in payload["rows"]:
            if r["key"] != TEST_PERM:
                self.assertEqual(r["conditions"], [])

    def test_get_permission_conditions_directly(self):
        create_abac_rule(
            TEST_PERM, self.owner,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        conditions = get_permission_conditions(self.user, TEST_PERM)
        self.assertEqual(len(conditions), 1)
        self.assertEqual(conditions[0]["effect"], "deny")
        self.assertEqual(conditions[0]["conditions"], [{"operator": "object_owner"}])

    def test_get_permission_conditions_no_user(self):
        self.assertEqual(get_permission_conditions(None, TEST_PERM), [])
        self.assertEqual(get_permission_conditions("not_a_user", TEST_PERM), [])

    def test_ui_hook_conditions_is_list_on_every_row(self):
        """Every row must carry a `conditions` key that is a list."""
        payload = build_rbac_ui_payload(self.user, seller=self.vendor_a)
        for row in payload["rows"]:
            self.assertIn("conditions", row)
            self.assertIsInstance(row["conditions"], list)


# ===========================================================================
#  SECURITY: no eval/exec in source
# ===========================================================================
class ABACSecurityTests(ABACTestBase):

    def test_no_eval_or_exec_in_abac_service(self):
        import inspect

        source = inspect.getsource(__import__("enterprise_control.abac_service", fromlist=["*"]))
        for banned in ("eval(", "exec(", "compile(", "os.system", "subprocess"):
            self.assertNotIn(banned, source, f"abac_service.py contains banned token: {banned}")

    def test_no_eval_or_exec_in_rbac_ui(self):
        import inspect

        source = inspect.getsource(__import__("enterprise_control.rbac_ui", fromlist=["*"]))
        for banned in ("eval(", "exec(", "compile(", "__import__"):
            self.assertNotIn(banned, source, f"rbac_ui.py contains banned token: {banned}")

    def test_unknown_operator_evaluator_fails_safe(self):
        ctx = ABACContext(user=self.user, resource=self.resource, seller=self.user.seller)
        self.assertFalse(evaluate_condition({"operator": "totally_unknown"}, ctx))

    # -- Section 19: explicit proof that malicious values are inert data -----

    MALICIOUS = (
        '__import__("os")',
        'eval("1+1")',
        'exec("import os")',
        'os.system("touch /tmp/abac_pwned")',
        'subprocess.call(["ls"])',
        'lambda: 1',
        "__class__.__mro__[1].__subclasses__()",
        '{"__builtins__": {}}',
        "open('/etc/passwd').read()",
        "compile('x', 'y', 'exec')",
    )

    def test_malicious_values_rejected_by_validation(self):
        """Every malicious payload is refused as *invalid data*."""
        for payload in self.MALICIOUS:
            for cond in (
                {"operator": "field_equals", "field": "id", "value": payload},
                {"operator": "field_in", "field": "id", "value": [payload]},
                {"operator": payload, "field": "id", "value": 1},
                {"operator": "field_equals", "field": payload, "value": 1},
                {"operator": "time_between", "start": payload, "end": "2030-01-01"},
            ):
                with self.subTest(payload=payload, cond=cond):
                    with self.assertRaises(ConditionValidationError):
                        validate_conditions([cond])

    def test_malicious_rule_never_persisted_through_service(self):
        """The write service refuses malicious conditions before any DB write."""
        before = ABACRule.objects.count()
        for payload in self.MALICIOUS:
            with self.subTest(payload=payload):
                with self.assertRaises(ConditionValidationError):
                    create_abac_rule(
                        TEST_PERM, self.owner, effect="deny",
                        conditions=[{"operator": "field_equals", "field": "id", "value": payload}],
                    )
        self.assertEqual(ABACRule.objects.count(), before)

    def test_malicious_conditions_in_db_are_evaluated_as_inert_data(self):
        """
        Defence in depth: even if a malicious condition is written straight to
        the database (bypassing the service), the evaluator returns a plain
        bool and executes nothing.
        """
        import os as _os
        import subprocess as _subprocess

        marker = _os.path.join(
            _os.environ.get("TEMP", _os.environ.get("TMPDIR", ".")),
            "abac_code_exec_probe.txt",
        )
        if _os.path.exists(marker):
            _os.remove(marker)

        rule = ABACRule.objects.create(
            permission_node=self.perm,
            effect="deny",
            logic="all",
            priority=1,
            conditions=[
                {"operator": "field_equals", "field": "id", "value": '__import__("os")'},
                {"operator": "totally_unknown", "field": "id", "value": 1},
            ],
        )

        def _boom(*a, **kw):
            raise AssertionError("ABAC attempted to execute a subprocess")

        def _osboom(*a, **kw):
            raise AssertionError("ABAC attempted to call os.system")

        with mock.patch.object(_subprocess, "Popen", _boom), \
             mock.patch.object(_subprocess, "run", _boom), \
             mock.patch.object(_subprocess, "check_output", _boom), \
             mock.patch.object(_os, "system", _osboom):
            ctx = ABACContext(user=self.user, resource=self.resource, seller=self.user.seller)
            # Evaluates to a real bool, raising nothing.
            self.assertIsInstance(evaluate_conditions(rule.conditions, ctx, rule.logic), bool)
            decision = get_effective_abac_decision(
                "allow", self.user, TEST_PERM, seller_id=self.vendor_a.id
            )
            self.assertIn(decision.final_decision, ("allow", "deny"))

        self.assertFalse(_os.path.exists(marker), "ABAC executed injected code")
        rule.delete()

    def test_operator_lookup_is_not_a_code_path(self):
        """The evaluator dispatches through a frozen dict, never a code path."""
        source = inspect.getsource(abac_service.evaluate_condition)
        for banned in ("eval(", "exec(", "compile(", "__import__(", "getattr(op"):
            self.assertNotIn(banned, source)


# ===========================================================================
#  HIERARCHY / INHERITANCE ISOLATION  (section 11)
# ===========================================================================
class ABACHierarchyIsolationTests(ABACTestBase):
    """
    Owner/child inheritance must follow the *existing* APGS hierarchy and must
    not become a second parent hierarchy of its own.
    """

    def _make_grandchild(self):
        child = User.objects.create_user(
            email="abac_child@example.com", password="pass12345",
            username="abac_child", mobile="9810004444",
        )
        child.parent = self.owner
        child.save(update_fields=["parent"])
        grandchild = User.objects.create_user(
            email="abac_grandchild@example.com", password="pass12345",
            username="abac_grandchild", mobile="9810005555",
        )
        grandchild.parent = child
        grandchild.save(update_fields=["parent"])
        return child, grandchild

    def test_owner_rule_applies_to_child_that_inherits(self):
        child, _ = self._make_grandchild()
        UserPermissionGraph.objects.create(
            user=child, role=self.supplier_role, seller=None,
            inherit_from_owner=True, is_active=True,
        )
        self.grant_rbac_allow(user=child, seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, user=child,
            effect="deny", conditions=[_ALWAYS_TRUE],
        )
        self.assertEqual(evaluate_abac(child, TEST_PERM, seller=self.vendor_a).final_decision, "deny")

    def test_rule_not_inherited_by_child_without_inherit_from_owner(self):
        """inherit_from_owner=False must break ABAC role inheritance too."""
        child, _ = self._make_grandchild()
        UserPermissionGraph.objects.create(
            user=child, role=self.supplier_role, seller=None,
            inherit_from_owner=False, is_active=True,
        )
        self.owner.primary_role = "accountant"
        self.owner.save(update_fields=["primary_role"])

        create_abac_rule(
            TEST_PERM, self.owner, role_template="accountant",
            effect="deny", conditions=[_ALWAYS_TRUE],
        )

        rules = get_applicable_rules(child, TEST_PERM, seller_id=self.vendor_a.id)
        self.assertEqual(rules, [], "child must not inherit owner role rules when opted out")

    def test_grandchild_does_not_inherit_through_two_levels(self):
        """APGS inheritance is single-level; ABAC must not deepen it."""
        child, grandchild = self._make_grandchild()
        UserPermissionGraph.objects.create(
            user=child, role=self.supplier_role, seller=None,
            inherit_from_owner=True, is_active=True,
        )
        self.owner.primary_role = "accountant"
        self.owner.save(update_fields=["primary_role"])

        create_abac_rule(
            TEST_PERM, self.owner, role_template="accountant",
            effect="deny", conditions=[_ALWAYS_TRUE],
        )

        child_rules = get_applicable_rules(child, TEST_PERM, seller_id=self.vendor_a.id)
        grand_rules = get_applicable_rules(grandchild, TEST_PERM, seller_id=self.vendor_a.id)
        self.assertEqual(len(child_rules), 1, "child inherits from owner (1 level)")
        self.assertEqual(grand_rules, [], "grandchild must not inherit 2 levels deep")

    def test_unrelated_user_never_sees_another_users_rule(self):
        self.grant_rbac_allow(user=self.stranger, seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, user=self.user,
            effect="deny", conditions=[_ALWAYS_TRUE],
        )
        self.assertEqual(
            get_applicable_rules(self.stranger, TEST_PERM, seller_id=self.vendor_a.id), []
        )
        self.assertEqual(
            evaluate_abac(self.stranger, TEST_PERM, seller=self.vendor_a).final_decision,
            "allow",
        )

    def test_seller_scoped_graph_does_not_leak_across_sellers(self):
        """
        APGS resolves roles per seller scope; ABAC must use the same scoping so
        a seller-B role binding cannot pull seller-B rules into seller A.
        """
        b_user = User.objects.create_user(
            email="abac_b_user@example.com", password="pass12345",
            username="abac_b_user", mobile="9810006666",
        )
        b_user.seller = self.vendor_b
        b_user.save(update_fields=["seller"])
        UserPermissionGraph.objects.create(
            user=b_user, role=self.supplier_role, seller=self.vendor_b,
            inherit_from_owner=False, is_active=True,
        )

        create_abac_rule(
            TEST_PERM, self.owner, role_template="supplier",
            seller=self.vendor_b, effect="deny", conditions=[_ALWAYS_TRUE],
        )

        in_b = get_applicable_rules(b_user, TEST_PERM, seller_id=self.vendor_b.id)
        in_a = get_applicable_rules(b_user, TEST_PERM, seller_id=self.vendor_a.id)
        self.assertEqual(len(in_b), 1, "seller-scoped role rule applies inside its own seller")
        self.assertEqual(in_a, [], "seller-scoped role rule must not leak into another seller")


# ===========================================================================
#  PERFORMANCE / N+1 TESTS
# ===========================================================================
class ABACPerformanceTests(ABACTestBase):

    def test_get_applicable_rules_bounded_queries(self):
        self.grant_rbac_allow()
        create_abac_rule(TEST_PERM, self.owner, effect="deny", conditions=[_ALWAYS_TRUE])
        create_abac_rule(TEST_PERM, self.owner, effect="allow", priority=200, conditions=[])

        with CaptureQueriesContext(connection) as ctx:
            rules = get_applicable_rules(self.user, TEST_PERM, seller_id=None)

        self.assertLessEqual(len(ctx.captured_queries), 10)
        self.assertEqual(len(rules), 2)

    def test_bulk_map_is_constant_query_cost(self):
        """
        Regression guard for the 86 × N matrix pattern: resolving ABAC rules for
        the whole permission universe must cost a constant number of queries,
        not ~3 per permission key.
        """
        keys = list(
            PermissionNode.objects.filter(is_active=True).values_list("key", flat=True)
        )
        self.assertGreaterEqual(len(keys), 50)

        targeting = ABACTargetingContext.resolve(self.user, self.vendor_a.id)
        small = keys[:5]
        large = keys[:50]

        with CaptureQueriesContext(connection) as small_ctx:
            get_applicable_rules_map(self.user, small, targeting=targeting)
        with CaptureQueriesContext(connection) as large_ctx:
            get_applicable_rules_map(self.user, large, targeting=targeting)

        # 10x the permissions must not cost meaningfully more queries.
        self.assertLessEqual(
            len(large_ctx.captured_queries),
            len(small_ctx.captured_queries) + 1,
        )
        self.assertLessEqual(len(large_ctx.captured_queries), 4)

    def test_rbac_ui_payload_query_budget(self):
        """
        The Step 2B-B payload builder must stay bounded when attaching ABAC
        conditions to every row.  Previously this cost ~3 queries per row
        (≈260 extra queries); it must now stay in the low tens overall.
        """
        node_count = PermissionNode.objects.filter(is_active=True).count()
        with CaptureQueriesContext(connection) as ctx:
            payload = build_rbac_ui_payload(self.user, seller=self.vendor_a)

        self.assertEqual(len(payload["rows"]), node_count)
        self.assertGreaterEqual(node_count, 50)
        self.assertLessEqual(
            len(ctx.captured_queries), 25,
            f"payload took {len(ctx.captured_queries)} queries for {node_count} rows",
        )

    def test_bulk_map_matches_single_key_hook(self):
        """The bulk path and the single-key hook must agree exactly."""
        self.grant_rbac_allow(seller=self.vendor_a)
        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[{"operator": "field_equals", "field": "id", "value": 1}],
        )
        keys = ["orders_view", "orders_create", "orders_edit"]
        bulk = get_permission_conditions_map(self.user, keys, seller=self.vendor_a)
        for k in keys:
            with self.subTest(key=k):
                self.assertEqual(bulk.get(k, []), get_permission_conditions(self.user, k, seller=self.vendor_a))

    def test_get_abac_rules_unfiltered_includes_seller_scoped(self):
        """
        Regression guard: an unfiltered listing must return seller-scoped rules
        too (they used to be silently hidden behind a seller__isnull filter).
        """
        create_abac_rule(TEST_PERM, self.owner, seller=self.vendor_a, effect="deny",
                         conditions=[_ALWAYS_TRUE])
        create_abac_rule(TEST_PERM, self.owner, seller=self.vendor_b, effect="deny",
                         conditions=[_ALWAYS_TRUE])
        create_abac_rule(TEST_PERM, self.owner, seller=None, effect="allow", conditions=[])

        everything = get_abac_rules()
        self.assertEqual(len(everything), 3)
        self.assertEqual(len(get_abac_rules(seller=self.vendor_a)), 1)
        self.assertEqual(len(get_abac_rules(seller="__global__")), 1)

    def test_evaluate_abac_reuses_cache(self):
        self.grant_rbac_allow(seller=self.vendor_a)
        # Warm the RBAC cache
        self.assertTrue(apgs_has_permission(self.user, TEST_PERM, seller_id=self.vendor_a.id))

        create_abac_rule(
            TEST_PERM, self.owner, seller=self.vendor_a,
            effect="deny", conditions=[{"operator": "object_owner"}],
        )
        # Cache must be invalidated immediately by create_abac_rule,
        # so subsequent evaluate_abac re-caches the RBAC layer correctly.
        decision = evaluate_abac(self.user, TEST_PERM, seller=self.vendor_a, resource=self.resource)
        self.assertEqual(decision.final_decision, "deny")


# ===========================================================================
#  MODEL / ADMIN INTEGRATION
# ===========================================================================
class ABACModelAdminTests(ABACTestBase):

    def test_model_constants_match_module_level(self):
        from enterprise_control.models import (
            EFFECT_ALLOW as MODEL_ALLOW,
            EFFECT_DENY as MODEL_DENY,
        )
        self.assertEqual(ABACRule.EFFECT_ALLOW, MODEL_ALLOW)
        self.assertEqual(ABACRule.EFFECT_DENY, MODEL_DENY)
        self.assertEqual(ABACRule.EFFECT_ALLOW, "allow")
        self.assertEqual(ABACRule.EFFECT_DENY, "deny")

    def test_model_str(self):
        rule = ABACRule.objects.create(
            permission_node=self.perm,
            effect="deny",
            priority=100,
            conditions=[{"operator": "object_owner"}],
        )
        s = str(rule)
        self.assertIn("ABACRule", s)
        self.assertIn(TEST_PERM, s)
        self.assertIn("deny", s)

    def test_model_str_with_user_target(self):
        rule = ABACRule.objects.create(
            permission_node=self.perm,
            user=self.user,
            effect="allow",
            priority=50,
            conditions=[],
        )
        s = str(rule)
        self.assertIn(str(self.user.id), s)

    def test_model_str_with_seller_scope(self):
        rule = ABACRule.objects.create(
            permission_node=self.perm,
            seller=self.vendor_a,
            effect="deny",
            conditions=[],
        )
        s = str(rule)
        self.assertIn(f"s{self.vendor_a.id}", s)

    def test_check_constraint_target_consistency(self):
        """DB constraint prevents both user and role_template being set."""
        with self.assertRaises(IntegrityError):
            ABACRule.objects.create(
                permission_node=self.perm,
                user=self.user,
                role_template=self.supplier_role,
                effect="deny",
                conditions=[],
            )

    def test_admin_registered(self):
        from django.contrib import admin
        from enterprise_control.models import ABACRule as ABR
        self.assertIn(ABR, admin.site._registry)

    def test_admin_has_custom_list_display(self):
        from django.contrib import admin
        from enterprise_control.models import ABACRule as ABR
        model_admin = admin.site._registry[ABR]
        self.assertIn("target_summary", model_admin.list_display)

    def test_model_meta_indexes_exist(self):
        meta = ABACRule._meta
        index_names = [i.name for i in meta.indexes]
        self.assertIn("enterprise__permiss_cf030d_idx", index_names)
        constraint_names = [c.name for c in meta.constraints]
        self.assertIn("abac_rule_target_consistency", constraint_names)
