"""
Phase 1B — F9/F10 permission precedence regression tests.

Covers the precedence contract implemented in ``accounts.models.User.has_permission``
and ``enterprise_control.services.user_can``::

    is_active -> is_superuser/is_staff -> primary_role == "owner"
    -> billing feature.* gate
    -> APGS decision  (ALLOW -> grant, DENY -> refuse, NO_DECISION -> continue)
    -> legacy permissions_json overlay (both spellings)
    -> hardcoded primary_role defaults
     -> Django has_perm()/group-name fallback
     -> ABAC narrowing (deny-only; enforced by BOTH user_can and has_permission
        since the Phase 1C F1 fix)

The four core scenarios required by Phase 1B:

    * APGS ALLOW  + legacy DENY  -> grant  (F10: legacy can no longer veto)
    * APGS DENY   + legacy ALLOW -> refuse (F9:  legacy can no longer grant)
    * APGS NO_DECISION + legacy ALLOW -> grant (compatibility preserved)
    * APGS NO_DECISION + legacy DENY  -> refuse (compatibility preserved)

plus missing-permission, superuser/staff/owner bypass, tenant (seller) scoping
and ABAC narrowing behaviour, and the guarantee that the legacy blob is never
rewritten by evaluation.

This module runs entirely inside Django's isolated test database.  It never
opens the live database and never uses an existing ``test_db.sqlite3``.
"""

from __future__ import annotations

import unittest
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.test import TestCase

from saas.models import (
    PermissionNode,
    RoleTemplate,
    RoleTemplatePermission,
    UserPermissionGraph,
    UserPermissionOverride,
)
from saas.utils.apgs import (
    APGS_ALLOW,
    APGS_DENY,
    APGS_NO_DECISION,
    apgs_decision,
    apgs_has_permission,
)
from saas.utils.permissions import user_has_permission
from vendors.models import Vendor

from enterprise_control.abac_service import get_effective_abac_decision
from enterprise_control.models import ABACRule
from enterprise_control.rbac_service import _invalidate_user_cache
from enterprise_control.services import user_can

User = get_user_model()

# Seeded enterprise node (from seed_enterprise_control).
PERM = "orders_view"
# Node created inside the test DB for the parent-key wildcard cases.
WILDCARD_PARENT = "orders"
# Legacy dotted toggle spelling and its canonical underscored twin.
DOTTED_PERM = "portal.view_invoices"
CANONICAL_PERM = "portal_view_invoices"
# A key that exists nowhere (no node, no blob, no role default, no Django perm).
ABSENT_KEY = "definitely_missing_permission"

# Non-permission entries overloaded onto the same JSON column (must never grant
# and must never be rewritten).
NON_PERMISSION_KEYS = (
    "allowed_ips",
    "blocked_ips",
    "require_trusted_device",
    "time_windows",
    "allowed_devices",
)


class PermissionPrecedenceTestBase(TestCase):
    """Throwaway fixtures created inside the isolated test database only."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )

        SeedCommand().handle()

    def setUp(self):
        # LocMemCache is process-wide and survives TestCase rollback, so every
        # test starts from a cold cache (mirrors tests_security_audit.py).
        cache.clear()
        self.addCleanup(cache.clear)

        self.actor = User.objects.create_user(
            email="prec_actor@example.com",
            password="pass12345",
            username="prec_actor",
            mobile="9810001001",
        )
        self.member = User.objects.create_user(
            email="prec_member@example.com",
            password="pass12345",
            username="prec_member",
            mobile="9810001002",
        )

    # -- fixture helpers ---------------------------------------------------

    def _blob(self, blob: dict) -> None:
        self.member.permissions_json = blob
        self.member.save(update_fields=["permissions_json"])

    def _node(self, key: str) -> PermissionNode:
        node, _ = PermissionNode.objects.update_or_create(
            key=key,
            defaults={
                "label": key.replace("_", " ").title(),
                "module": key.split("_", 1)[0],
                "is_active": True,
            },
        )
        return node

    def _override(self, key: str, effect: str, *, seller=None) -> None:
        """Write a canonical row-level override and invalidate like the service."""
        node = self._node(key)
        if effect == "none":
            UserPermissionOverride.objects.filter(
                user=self.member, permission=node, seller=seller
            ).delete()
        else:
            UserPermissionOverride.objects.update_or_create(
                user=self.member,
                seller=seller,
                permission=node,
                defaults={"effect": effect, "note": "phase1b-test"},
            )
        _invalidate_user_cache(self.member.id, seller_id=getattr(seller, "id", None))

    def _assign_graph(self, role: RoleTemplate, *, seller=None) -> None:
        UserPermissionGraph.objects.filter(user=self.member).update(is_active=False)
        UserPermissionGraph.objects.create(
            user=self.member,
            seller=seller,
            role=role,
            inherit_from_owner=True,
            is_active=True,
        )
        _invalidate_user_cache(self.member.id, seller_id=getattr(seller, "id", None))

    def _role(self, key: str, *, allow=(), deny=()) -> RoleTemplate:
        role, _ = RoleTemplate.objects.update_or_create(
            key=key,
            defaults={"label": key, "is_system": False, "is_active": True},
        )
        for pk in allow:
            RoleTemplatePermission.objects.update_or_create(
                role=role, permission=self._node(pk), defaults={"effect": "allow"}
            )
        for pk in deny:
            RoleTemplatePermission.objects.update_or_create(
                role=role, permission=self._node(pk), defaults={"effect": "deny"}
            )
        return role

    def _assert_apgs(self, key: str, expected: str, *, seller=None) -> None:
        sid = getattr(seller, "id", None)
        self.assertEqual(apgs_decision(self.member, key, seller_id=sid), expected)
        self.assertEqual(
            apgs_has_permission(self.member, key, seller_id=sid),
            expected == APGS_ALLOW,
        )

    def _assert_all_evaluators(self, key: str, expected: bool) -> None:
        self.assertEqual(self.member.has_permission(key), expected, msg="has_permission")
        self.assertEqual(user_has_permission(self.member, key), expected, msg="user_has_permission")
        self.assertEqual(user_can(self.member, key), expected, msg="user_can")


# ---------------------------------------------------------------------------
# 1. The three distinct APGS outcomes exist and behave exactly like the old
#    boolean resolver did (True only on ALLOW).
# ---------------------------------------------------------------------------
class ApgsThreeOutcomeTests(PermissionPrecedenceTestBase):
    def test_outcomes_are_distinct_values(self):
        self.assertNotEqual(APGS_ALLOW, APGS_DENY)
        self.assertNotEqual(APGS_ALLOW, APGS_NO_DECISION)
        self.assertNotEqual(APGS_DENY, APGS_NO_DECISION)

    def test_no_decision_when_user_has_no_apgs_state(self):
        self._assert_apgs(PERM, APGS_NO_DECISION)

    def test_allow_outcome_on_explicit_override(self):
        self._override(PERM, "allow")
        self._assert_apgs(PERM, APGS_ALLOW)

    def test_deny_outcome_on_explicit_override(self):
        self._override(PERM, "deny")
        self._assert_apgs(PERM, APGS_DENY)

    def test_deny_wins_inside_apgs(self):
        role = self._role("prec_allow_deny", allow=[PERM])
        self._assign_graph(role)
        self._assert_apgs(PERM, APGS_ALLOW)
        self._override(PERM, "deny")
        self._assert_apgs(PERM, APGS_DENY)

    def test_empty_or_absent_key_is_no_decision(self):
        self._assert_apgs("", APGS_NO_DECISION)
        self._assert_apgs(ABSENT_KEY, APGS_NO_DECISION)


# ---------------------------------------------------------------------------
# 2. F9: legacy True must not grant over an explicit APGS DENY.
#    F10: legacy False must not veto an explicit APGS ALLOW.
# ---------------------------------------------------------------------------
class LegacyOverlayVersusApgsTests(PermissionPrecedenceTestBase):
    def test_f9_apgs_deny_beats_legacy_allow(self):
        self._override(PERM, "deny")
        self._blob({PERM: True})

        # Precondition: APGS on its own refuses the permission.
        self._assert_apgs(PERM, APGS_DENY)

        self._assert_all_evaluators(PERM, False)

    def test_f9_apgs_deny_beats_legacy_allow_both_spellings(self):
        """khataapp stores both spellings; neither may grant over an APGS DENY."""
        self._node(CANONICAL_PERM)
        self._override(CANONICAL_PERM, "deny")
        self._blob({DOTTED_PERM: True, CANONICAL_PERM: True})

        self.assertFalse(self.member.has_permission(DOTTED_PERM))
        self.assertFalse(self.member.has_permission(CANONICAL_PERM))
        self.assertFalse(user_can(self.member, DOTTED_PERM))

    def test_f10_apgs_allow_beats_legacy_deny(self):
        self._override(PERM, "allow")
        self._blob({PERM: False})

        # Precondition: APGS on its own grants the permission.
        self._assert_apgs(PERM, APGS_ALLOW)

        self._assert_all_evaluators(PERM, True)

    def test_f10_apgs_allow_beats_legacy_deny_both_spellings(self):
        self._node(CANONICAL_PERM)
        self._override(CANONICAL_PERM, "allow")
        self._blob({DOTTED_PERM: False, CANONICAL_PERM: False})

        self.assertTrue(self.member.has_permission(DOTTED_PERM))
        self.assertTrue(self.member.has_permission(CANONICAL_PERM))
        self.assertTrue(user_can(self.member, CANONICAL_PERM))

    def test_apgs_deny_beats_role_edge_allow_and_legacy_allow(self):
        role = self._role("prec_allow_role", allow=[PERM])
        self._assign_graph(role)
        self._override(PERM, "deny")
        self._blob({PERM: True})
        self._assert_apgs(PERM, APGS_DENY)
        self._assert_all_evaluators(PERM, False)

    def test_role_edge_deny_beats_legacy_allow(self):
        role = self._role("prec_deny_role", deny=[PERM])
        self._assign_graph(role)
        self._blob({PERM: True})
        self._assert_apgs(PERM, APGS_DENY)
        self._assert_all_evaluators(PERM, False)

    def test_role_edge_allow_beats_legacy_deny(self):
        role = self._role("prec_allow_only_role", allow=[PERM])
        self._assign_graph(role)
        self._blob({PERM: False})
        self._assert_apgs(PERM, APGS_ALLOW)
        self._assert_all_evaluators(PERM, True)


# ---------------------------------------------------------------------------
# 3. Compatibility: when APGS has NO decision, the legacy overlay still
#    decides -- every Phase 1A/N1 contract is preserved.
# ---------------------------------------------------------------------------
class LegacyOverlayWhenApgsSilentTests(PermissionPrecedenceTestBase):
    def test_no_decision_legacy_allow_grants(self):
        self._assert_apgs(PERM, APGS_NO_DECISION)
        self._blob({PERM: True})
        self._assert_all_evaluators(PERM, True)

    def test_no_decision_legacy_deny_denies(self):
        self._blob({PERM: False})
        self._assert_all_evaluators(PERM, False)

    def test_no_decision_missing_everywhere_denies(self):
        self._assert_apgs(ABSENT_KEY, APGS_NO_DECISION)
        self._assert_all_evaluators(ABSENT_KEY, False)

    def test_legacy_deny_still_overrides_role_default(self):
        # Control: with no overlay the hardcoded `billing` role default grants it.
        self.member.primary_role = "billing"
        self.member.save(update_fields=["primary_role"])
        self.assertTrue(self.member.has_permission("create_order"))

        self._blob({"create_order": False})
        self.assertFalse(self.member.has_permission("create_order"))

        # ...and grants again once the overlay is cleared.
        self._blob({})
        self.assertTrue(self.member.has_permission("create_order"))

    def test_dotted_storage_visible_in_both_ask_spellings(self):
        """Phase 1A/N1 compatibility, untouched by the F9/F10 reorder."""
        self._node(CANONICAL_PERM)
        self._blob({DOTTED_PERM: True})
        self.assertTrue(self.member.has_permission(DOTTED_PERM))
        self.assertTrue(self.member.has_permission(CANONICAL_PERM))

    def test_non_permission_keys_do_not_grant_and_are_preserved(self):
        blob = {
            "allowed_ips": ["10.0.0.0/8"],
            "blocked_ips": [],
            "require_trusted_device": True,
            "time_windows": {"mon": ["09:00", "18:00"]},
            "allowed_devices": ["device-1"],
        }
        self._blob(dict(blob))
        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_can(self.member, PERM))
        self.member.refresh_from_db()
        self.assertEqual(self.member.permissions_json, blob)


# ---------------------------------------------------------------------------
# 4. Django permission / group fallback and the APGS parent-key wildcard.
# ---------------------------------------------------------------------------
class LowerLayerFallbackTests(PermissionPrecedenceTestBase):
    def test_group_name_grants_when_apgs_silent(self):
        group, _ = Group.objects.get_or_create(name=PERM)
        self.member.groups.add(group)
        self._assert_apgs(PERM, APGS_NO_DECISION)
        self.assertTrue(self.member.has_permission(PERM))

    def test_apgs_deny_beats_django_group_fallback(self):
        group, _ = Group.objects.get_or_create(name=PERM)
        self.member.groups.add(group)
        self._override(PERM, "deny")
        self._assert_apgs(PERM, APGS_DENY)
        self.assertFalse(self.member.has_permission(PERM))

    def test_wildcard_allow_beats_legacy_deny(self):
        """allow `orders` -> `orders_view` allowed; a legacy False cannot veto."""
        self._override(WILDCARD_PARENT, "allow")
        self._blob({PERM: False})
        self._assert_apgs(PERM, APGS_ALLOW)
        self.assertTrue(self.member.has_permission(PERM))

    def test_wildcard_deny_prefix_blocks(self):
        self._override(WILDCARD_PARENT, "allow")
        self._override(PERM, "deny")
        self._assert_apgs(PERM, APGS_DENY)
        self.assertFalse(self.member.has_permission(PERM))


# ---------------------------------------------------------------------------
# 5. Bypasses and the feature.* subscription gate are preserved.
# ---------------------------------------------------------------------------
class BypassAndGateTests(PermissionPrecedenceTestBase):
    def test_superuser_bypasses_apgs_deny_and_legacy_deny(self):
        self.member.is_superuser = True
        self.member.save(update_fields=["is_superuser"])
        self._override(PERM, "deny")
        self._blob({PERM: False})
        self._assert_apgs(PERM, APGS_ALLOW)  # explicit bypass before any state
        self._assert_all_evaluators(PERM, True)

    def test_staff_bypasses_apgs_deny_and_legacy_deny(self):
        self.member.is_staff = True
        self.member.save(update_fields=["is_staff"])
        self._override(PERM, "deny")
        self._blob({PERM: False})
        self._assert_all_evaluators(PERM, True)

    def test_owner_bypasses_apgs_deny_and_legacy_deny(self):
        self.member.primary_role = "owner"
        self.member.save(update_fields=["primary_role"])
        self._override(PERM, "deny")
        self._blob({PERM: False})
        self._assert_all_evaluators(PERM, True)

    def test_inactive_user_is_denied_by_has_permission(self):
        self.member.is_active = False
        self.member.save(update_fields=["is_active"])
        self._override(PERM, "allow")
        self._blob({PERM: True})
        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_has_permission(self.member, PERM))
        # KNOWN GAP (Phase 1C): user_can does not check is_active and APGS does
        # not either, so it still reports the grant.  Recorded, not fixed here.

    def test_feature_gate_denies_without_a_plan_even_with_blob_true(self):
        self._blob({"feature:field.agents": True})
        self.assertFalse(self.member.has_permission("feature:field.agents"))

    def test_feature_gate_grants_with_an_entitled_override(self):
        from billing.models import FeatureRegistry, UserFeatureOverride

        feature, _ = FeatureRegistry.objects.get_or_create(
            key="field.agents", defaults={"label": "Field Agents", "active": True}
        )
        UserFeatureOverride.objects.create(user=self.member, feature=feature, is_enabled=True)
        self._blob({"feature:field.agents": True})
        self.assertTrue(self.member.has_permission("feature:field.agents"))

    def test_empty_feature_key_is_denied(self):
        self.assertFalse(self.member.has_permission("feature."))
        self.assertFalse(self.member.has_permission("feature:"))


# ---------------------------------------------------------------------------
# 6. Tenant (seller) scoping: a seller-scoped APGS decision is authoritative
#    for that scope and silent elsewhere.
# ---------------------------------------------------------------------------
class TenantScopedPrecedenceTests(PermissionPrecedenceTestBase):
    def setUp(self):
        super().setUp()
        self.owner_b = User.objects.create_user(
            email="prec_owner_b@example.com",
            password="pass12345",
            username="prec_owner_b",
            mobile="9810002001",
        )
        self.vendor_a = Vendor.objects.create(
            owner=self.actor, name="Precedence Vendor A", subdomain="prec-vendor-a"
        )
        self.vendor_b = Vendor.objects.create(
            owner=self.owner_b, name="Precedence Vendor B", subdomain="prec-vendor-b"
        )
        self.member.seller = self.vendor_a
        self.member.save(update_fields=["seller"])

    def test_seller_scoped_deny_beats_legacy_allow(self):
        self._override(PERM, "deny", seller=self.vendor_a)
        self._blob({PERM: True})

        # The member's own scope resolves through vendor A: explicit DENY.
        self._assert_apgs(PERM, APGS_DENY, seller=self.vendor_a)
        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_can(self.member, PERM))

        # In vendor B's scope APGS is silent, so the legacy overlay still grants.
        self._assert_apgs(PERM, APGS_NO_DECISION, seller=self.vendor_b)
        self.assertEqual(apgs_decision(self.member, PERM, seller_id=self.vendor_b.id), APGS_NO_DECISION)

    def test_global_allow_with_seller_deny(self):
        self._override(PERM, "allow")  # global
        self._override(PERM, "deny", seller=self.vendor_a)

        self._assert_apgs(PERM, APGS_DENY, seller=self.vendor_a)
        self._assert_apgs(PERM, APGS_ALLOW, seller=self.vendor_b)
        self.assertFalse(self.member.has_permission(PERM))  # member's scope is vendor A

    def test_seller_scoped_allow_beats_legacy_deny(self):
        self._override(PERM, "allow", seller=self.vendor_a)
        self._blob({PERM: False})
        self._assert_apgs(PERM, APGS_ALLOW, seller=self.vendor_a)
        self.assertTrue(self.member.has_permission(PERM))


# ---------------------------------------------------------------------------
# 7. ABAC narrowing (F1, fixed in Phase 1C-Fix 1): the deny-only narrowing is
#    now enforced by has_permission too, so the two resolvers cannot disagree.
# ---------------------------------------------------------------------------
class AbacNarrowingPreservedTests(PermissionPrecedenceTestBase):
    def test_abac_deny_narrows_user_can_even_with_apgs_allow(self):
        node = self._node(PERM)
        self._override(PERM, "allow")
        ABACRule.objects.create(
            permission_node=node,
            user=self.member,
            seller=None,
            effect=ABACRule.EFFECT_DENY,
            logic=ABACRule.LOGIC_ALL,
            priority=900,
            conditions=[],  # a deny rule with no conditions denies unconditionally
            is_active=True,
        )
        cache.clear()

        decision = get_effective_abac_decision("allow", self.member, PERM)
        self.assertEqual(decision.final_decision, "deny")  # engine really denies
        self.assertFalse(user_can(self.member, PERM))

    def test_apgs_deny_is_not_rescued_by_abac(self):
        self._override(PERM, "deny")
        self.assertFalse(user_can(self.member, PERM))


# ---------------------------------------------------------------------------
# 7b. F1 parity (Phase 1C-Fix 1): has_permission applies the SAME deny-only
#     ABAC narrowing user_can applies.  These tests prove:
#       * ABAC DENY narrows has_permission and every caller built on it
#         (user_has_permission, the @require_permission decorator);
#       * ABAC ALLOW alone can never grant a permission RBAC does not grant;
#       * the approved superuser/staff/owner bypasses still win over ABAC;
#       * user_can and has_permission agree under an ABAC deny;
#       * an ABAC allow rule whose conditions fail still narrows (constraint);
#       * the fail-open-on-unexpected-ABAC-error behaviour is preserved.
# ---------------------------------------------------------------------------
class AbacParityTests(PermissionPrecedenceTestBase):
    """F1 regression: ABAC deny-only narrowing inside has_permission()."""

    def _deny_rule(self, *, user=None, seller=None, conditions=None, effect=ABACRule.EFFECT_DENY):
        return ABACRule.objects.create(
            permission_node=self._node(PERM),
            user=user if user is not None else self.member,
            seller=seller,
            effect=effect,
            logic=ABACRule.LOGIC_ALL,
            priority=900,
            conditions=[] if conditions is None else conditions,
            is_active=True,
        )

    # -- ABAC DENY narrows the previously ABAC-blind callers ----------------

    def test_f1_abac_deny_blocks_has_permission(self):
        """F1: an ABAC deny rule must make has_permission return False."""
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()

        # Precondition: the ABAC engine really denies.
        self.assertEqual(
            get_effective_abac_decision("allow", self.member, PERM).final_decision,
            "deny",
        )
        # Enforcement agrees with the ABAC engine.
        self.assertFalse(self.member.has_permission(PERM))

    def test_f1_abac_deny_blocks_user_has_permission(self):
        """The same deny must reach saas.utils.permissions.user_has_permission."""
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()
        self.assertFalse(user_has_permission(self.member, PERM))

    def test_f1_abac_deny_blocks_require_permission_decorated_view(self):
        """The @require_permission decorator must deny under the same rule."""
        from django.http import HttpResponse

        from saas.utils.permissions import require_permission

        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()

        @require_permission(PERM)
        def view(request):
            return HttpResponse("ok")

        request = type("Req", (), {"user": self.member})()
        with self.assertRaises(PermissionDenied):
            view(request)

    def test_f1_abac_deny_blocks_user_can_and_has_permission_agree(self):
        """user_can and has_permission can no longer disagree under ABAC deny."""
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()
        self.assertFalse(user_can(self.member, PERM))
        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_has_permission(self.member, PERM))

    def test_f1_abac_deny_blocks_legacy_overlay_grant(self):
        """ABAC also narrows a grant coming from the legacy overlay (no APGS)."""
        self._assert_apgs(PERM, APGS_NO_DECISION)
        self._blob({PERM: True})
        self._deny_rule()
        cache.clear()
        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_can(self.member, PERM))

    def test_f1_abac_allow_rule_with_failing_conditions_narrows_has_permission(self):
        """Constraint semantics: an allow rule whose conditions fail = deny."""
        self._override(PERM, "allow")
        self._deny_rule(
            effect=ABACRule.EFFECT_ALLOW,
            conditions=[{"operator": "field_equals", "field": "id", "value": -1}],
        )
        cache.clear()
        self.assertEqual(
            get_effective_abac_decision("allow", self.member, PERM).final_decision,
            "deny",
        )
        self.assertFalse(self.member.has_permission(PERM))

    def test_f1_abac_deny_rule_with_unmet_conditions_keeps_the_grant(self):
        """A deny rule whose conditions do NOT match must not narrow."""
        self._override(PERM, "allow")
        self._deny_rule(
            conditions=[{"operator": "field_equals", "field": "id", "value": -1}],
        )
        cache.clear()
        self.assertTrue(self.member.has_permission(PERM))
        self.assertTrue(user_can(self.member, PERM))

    # -- ABAC ALLOW alone can never grant -----------------------------------

    def test_f1_abac_allow_alone_cannot_grant_without_rbac(self):
        """ABAC can never escalate: an allow rule cannot grant by itself."""
        # No APGS state, no overlay, no role default, no Django permission.
        self._assert_apgs(PERM, APGS_NO_DECISION)
        self._deny_rule(effect=ABACRule.EFFECT_ALLOW, conditions=[])
        cache.clear()

        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_can(self.member, PERM))
        self.assertFalse(user_has_permission(self.member, PERM))

    def test_f1_abac_allow_rule_cannot_override_an_apgs_deny(self):
        """An ABAC allow rule must not rescue a permission APGS denies."""
        self._override(PERM, "deny")
        self._deny_rule(effect=ABACRule.EFFECT_ALLOW, conditions=[])
        cache.clear()
        self.assertFalse(self.member.has_permission(PERM))
        self.assertFalse(user_can(self.member, PERM))

    # -- approved bypasses still win over ABAC ------------------------------

    def test_f1_superuser_bypass_still_wins_over_abac_deny(self):
        """Documented policy: superuser is system-level, not subject to ABAC."""
        self.member.is_superuser = True
        self.member.save(update_fields=["is_superuser"])
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()
        self.assertTrue(self.member.has_permission(PERM))
        self.assertTrue(user_can(self.member, PERM))

    def test_f1_staff_bypass_still_wins_over_abac_deny(self):
        """Documented policy: staff is system-level, not subject to ABAC."""
        self.member.is_staff = True
        self.member.save(update_fields=["is_staff"])
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()
        self.assertTrue(self.member.has_permission(PERM))
        self.assertTrue(user_can(self.member, PERM))

    def test_f1_owner_bypass_still_wins_over_abac_deny(self):
        """Documented policy: primary_role=="owner" is a full bypass."""
        self.member.primary_role = "owner"
        self.member.save(update_fields=["primary_role"])
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()
        self.assertTrue(self.member.has_permission(PERM))

    def test_f1_inactive_user_is_denied_before_abac(self):
        """is_active stays the first check and denies before ABAC is consulted."""
        self.member.is_active = False
        self.member.save(update_fields=["is_active"])
        self._override(PERM, "allow")
        self._deny_rule(effect=ABACRule.EFFECT_ALLOW, conditions=[])
        cache.clear()
        self.assertFalse(self.member.has_permission(PERM))

    # -- fail-open on unexpected ABAC errors is preserved -------------------

    def test_f1_unexpected_abac_error_fails_open(self):
        """has_permission must keep the RBAC grant when ABAC errors unexpectedly."""
        self._override(PERM, "allow")
        cache.clear()
        with mock.patch(
            "enterprise_control.abac_service.get_effective_abac_decision",
            side_effect=RuntimeError("simulated ABAC backend error"),
        ):
            # abac_narrow fails OPEN for read/UI paths — the grant survives.
            self.assertTrue(self.member.has_permission(PERM))

    def test_f1_evaluator_matrix_agreement_with_abac_deny(self):
        """Every evaluator must return the same answer under an ABAC deny."""
        self._override(PERM, "allow")
        self._deny_rule()
        cache.clear()
        self._assert_all_evaluators(PERM, False)

    def test_f1_no_abac_rules_leaves_decisions_unchanged(self):
        """With no ABAC rules the narrowing is a no-op (backward compatible)."""
        self._override(PERM, "allow")
        cache.clear()
        self._assert_all_evaluators(PERM, True)


# ---------------------------------------------------------------------------
# 8. Cross-evaluator consistency and blob immutability under the new rule.
# ---------------------------------------------------------------------------
class EvaluatorConsistencyTests(PermissionPrecedenceTestBase):
    def test_all_three_evaluators_agree_across_the_matrix(self):
        scenarios = [
            ("apgs:none, blob:absent", None, None, False),
            ("apgs:none, blob:true", None, True, True),
            ("apgs:none, blob:false", None, False, False),
            ("apgs:allow, blob:absent", "allow", None, True),
            ("apgs:allow, blob:true", "allow", True, True),
            ("apgs:allow, blob:false", "allow", False, True),   # F10 fixed
            ("apgs:deny, blob:absent", "deny", None, False),
            ("apgs:deny, blob:true", "deny", True, False),      # F9 fixed
            ("apgs:deny, blob:false", "deny", False, False),
        ]
        for label, effect, blob_value, expected in scenarios:
            with self.subTest(label):
                # Reset APGS state for the member between scenarios.
                UserPermissionOverride.objects.filter(user=self.member).delete()
                UserPermissionGraph.objects.filter(user=self.member).delete()
                _invalidate_user_cache(self.member.id)
                cache.clear()
                if effect is not None:
                    self._override(PERM, effect)
                self._blob({} if blob_value is None else {PERM: blob_value})
                self._assert_apgs(
                    PERM,
                    {"allow": APGS_ALLOW, "deny": APGS_DENY, None: APGS_NO_DECISION}[effect],
                )
                self._assert_all_evaluators(PERM, expected)

    def test_blob_is_never_rewritten_by_evaluation(self):
        blob = {
            PERM: False,
            DOTTED_PERM: True,
            "allowed_ips": ["10.0.0.0/8"],
            "time_windows": {"mon": ["09:00", "18:00"]},
        }
        self._override(PERM, "allow")
        self._override(CANONICAL_PERM, "deny")
        self._node(CANONICAL_PERM)
        self._blob(dict(blob))

        self.member.has_permission(PERM)
        self.member.has_permission(CANONICAL_PERM)
        user_can(self.member, PERM)
        user_can(self.member, CANONICAL_PERM)
        user_has_permission(self.member, PERM)

        self.member.refresh_from_db()
        self.assertEqual(self.member.permissions_json, blob)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
