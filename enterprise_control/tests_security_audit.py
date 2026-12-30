"""
STEP 2D — SECURITY AUDIT REPRODUCTIONS (read-only against production code).

This module contains NO production code changes.  Every test here reproduces a
defect found during the RBAC/ABAC security audit and asserts the *correct*
behaviour.  Still-open defects are marked ``unittest.expectedFailure`` so the
suite stays green and the fix cannot be forgotten; fixed defects carry the
marker no more and run as ordinary regression tests (Phase 1B fixed F9/F10 —
see :class:`LegacyPermissionsJsonTests`).

Why ``expectedFailure`` instead of a plain assertion:

* It proves the defect is real and reproducible (the task requires proof before
  any fix -- see the "STOP and report" rule for legacy ``permissions_json``).
* It keeps the suite GREEN, so the existing green baseline stays meaningful.
* When someone fixes a defect the test turns into an ``unexpected success``,
  which Django reports loudly -- so the fix cannot be forgotten.

Rules honoured by this module:

* It never touches the live database (Django's test runner uses an in-memory
  SQLite database; ``TEST["NAME"]`` is ``None`` in ``khatapro.settings``).
* Permission precedence and the cache architecture are changed only by the
  production fix that closes the finding (Phase 1B re-resolved F9/F10); every
  still-open conflict below is REPORTED, not silently fixed.

Findings reproduced here
--------------------
F1  ABAC deny rules are not consulted by ``User.has_permission``  (FIXED in
    Phase 1C-Fix 1 — ``has_permission`` now applies the same deny-only ABAC
    narrowing as ``user_can``; the ``expectedFailure`` marker was removed in
    the same change that closed it).
F5  The APGS permset cache key omits recursion depth, so ``inherit_from_owner``
    leaks a grandparent's grants to a grandchild (multi-level inheritance).
F9  Legacy ``permissions_json`` can GRANT a permission APGS explicitly DENIES.
F10 Legacy ``permissions_json`` can DENY a permission APGS explicitly ALLOWS,
    and no canonical write path can repair it.
F13 On the configured LocMemCache backend the "invalidate every seller scope"
    fallback only deletes two keys, so a revoked grant stays live elsewhere.

F9/F10 were fixed in Phase 1B (APGS three-outcome decision outranks the legacy
overlay), so their tests run without the ``expectedFailure`` marker below.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from saas.models import (
    PermissionNode,
    UserPermissionGraph,
    UserPermissionOverride,
)
from saas.utils.apgs import apgs_has_permission
from vendors.models import Vendor

from enterprise_control.abac_service import get_effective_abac_decision
from enterprise_control.models import ABACRule
from enterprise_control.rbac_service import _invalidate_user_cache

User = get_user_model()

# Two permissions with completely different prefixes so the APGS parent-key
# wildcard ("orders" -> "orders_view") can never influence these assertions.
PERM_A = "billing_view"
PERM_B = "orders_view"


class SecurityAuditTestBase(TestCase):
    """Throwaway fixtures only -- created inside the in-memory test database."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )

        SeedCommand().handle()

    def setUp(self):
        # LocMemCache is process-wide and survives TestCase rollback, so every
        # test must start from a cold cache or results become order-dependent.
        cache.clear()
        self.addCleanup(cache.clear)

        self.actor = User.objects.create_user(
            email="audit_actor@example.com",
            password="pass12345",
            username="audit_actor",
            mobile="9810009001",
        )
        self.victim = User.objects.create_user(
            email="audit_victim@example.com",
            password="pass12345",
            username="audit_victim",
            mobile="9810009002",
        )
        self.victim.parent = self.actor
        self.victim.save(update_fields=["parent"])

        self.perm_a = PermissionNode.objects.get(key=PERM_A)
        self.perm_b = PermissionNode.objects.get(key=PERM_B)

    def grant(self, user, permission, effect=UserPermissionOverride.EFFECT_ALLOW,
              seller=None):
        """Write a canonical row-level override and invalidate like the service."""
        UserPermissionOverride.objects.create(
            user=user,
            seller=seller,
            permission=permission,
            effect=effect,
        )
        _invalidate_user_cache(user.id, seller_id=getattr(seller, "id", None))


class LegacyPermissionsJsonTests(SecurityAuditTestBase):
    """
    F9 / F10 -- legacy ``permissions_json`` no longer outranks APGS/RBAC.

    Phase 1B fix: ``accounts.models.User.has_permission`` now consults
    ``saas.utils.apgs.apgs_decision`` BEFORE the legacy overlay, and
    ``enterprise_control.services.user_can`` only falls back to
    ``has_permission`` when APGS has NO decision::

        is_active -> is_superuser/is_staff -> primary_role=="owner"
        -> billing feature.* gate -> APGS decision (ALLOW wins / DENY wins)
        -> permissions_json  (only consulted on APGS NO_DECISION)
        -> hardcoded primary_role defaults -> has_perm()/group-name

    These two tests were ``@unittest.expectedFailure`` reproductions of F9/F10;
    the decorators are removed in the same change that fixes them, so they are
    now ordinary regression tests.  ``enterprise_control.rbac_service``
    deliberately never writes ``permissions_json``.
    """

    def test_f9_legacy_true_must_not_grant_over_an_apgs_deny(self):
        """A legacy True must NOT be able to override an explicit APGS DENY."""
        self.grant(self.victim, self.perm_b,
                   effect=UserPermissionOverride.EFFECT_DENY)

        # Precondition: APGS on its own correctly refuses the permission.
        self.assertFalse(apgs_has_permission(self.victim, PERM_B))

        self.victim.permissions_json = {PERM_B: True}
        self.victim.save(update_fields=["permissions_json"])
        cache.clear()

        # Correct behaviour: the explicit deny stands.
        self.assertFalse(self.victim.has_permission(PERM_B))

    def test_f10_legacy_false_must_not_block_an_explicit_apgs_allow(self):
        """
        A legacy False must NOT silently veto an explicit APGS ALLOW.

        This is the worse direction: an admin performing the documented
        ``set_user_permission(user, key, "allow")`` action cannot restore
        access while a stale ``permissions_json[key] = False`` remains, and
        the RBAC/ABAC UIs still render the row as allowed.
        """
        self.grant(self.victim, self.perm_b)

        # Precondition: APGS on its own correctly grants the permission.
        self.assertTrue(apgs_has_permission(self.victim, PERM_B))

        self.victim.permissions_json = {PERM_B: False}
        self.victim.save(update_fields=["permissions_json"])
        cache.clear()

        # Correct behaviour: the explicit allow stands.
        self.assertTrue(self.victim.has_permission(PERM_B))


class AbacEnforcementTests(SecurityAuditTestBase):
    """
    F1 -- ``User.has_permission`` never consults ABAC.  FIXED (Phase 1C-Fix 1).

    ``accounts.models.User.has_permission`` now applies the same deny-only ABAC
    narrowing as ``enterprise_control.services.user_can`` (via
    ``abac_service.abac_narrow``), so an ABAC deny rule blocks every
    ``has_permission`` caller — including ``saas.utils.permissions``
    ``user_has_permission`` and the ``@require_permission`` decorator — while
    ABAC still can never grant a permission by itself and the documented
    superuser/staff/owner bypasses still win over an ABAC deny.
    """

    def test_f1_abac_deny_must_block_user_has_permission(self):
        """An ABAC deny rule must make ``has_permission`` return False."""
        self.grant(self.victim, self.perm_b)

        ABACRule.objects.create(
            permission_node=self.perm_b,
            user=self.victim,
            seller=None,
            effect=ABACRule.EFFECT_DENY,
            logic=ABACRule.LOGIC_ALL,
            priority=900,
            conditions=[],  # a deny rule with no conditions denies unconditionally
            is_active=True,
        )
        cache.clear()

        decision = get_effective_abac_decision("allow", self.victim, PERM_B)
        # Precondition: the ABAC engine really does deny.
        self.assertEqual(decision.final_decision, "deny")

        # Correct behaviour: enforcement agrees with the ABAC engine.
        self.assertFalse(self.victim.has_permission(PERM_B))


class ApgsInheritanceCacheTests(SecurityAuditTestBase):
    """
    F5 -- the permset cache key omits recursion depth.

    ``saas/utils/apgs.py`` keys the cache on ``u<id>:s<seller>`` only, but reads
    the cache BEFORE the ``depth < 1`` guard.  When a parent's set is first
    built at depth 0 (so it already contains the grandparent's grants) and is
    later re-used as a depth-1 lookup for its own child, the child receives the
    grandparent's grants too.  ``inherit_from_owner`` is therefore multi-level
    and evaluation-order dependent, contradicting its "single level" comment.
    """

    def _chain(self):
        grandparent = User.objects.create_user(
            email="audit_gp@example.com", password="pass12345",
            username="audit_gp", mobile="9810009011",
        )
        parent = User.objects.create_user(
            email="audit_parent@example.com", password="pass12345",
            username="audit_parent", mobile="9810009012",
        )
        parent.parent = grandparent
        parent.save(update_fields=["parent"])
        child = User.objects.create_user(
            email="audit_child@example.com", password="pass12345",
            username="audit_child", mobile="9810009013",
        )
        child.parent = parent
        child.save(update_fields=["parent"])

        for u in (parent, child):
            UserPermissionGraph.objects.create(
                user=u, role=None, seller=None, inherit_from_owner=True, is_active=True,
            )

        # Only the grandparent holds this permission directly.
        self.grant(grandparent, self.perm_a)
        return grandparent, parent, child

    def test_f5_grandparent_grants_must_not_reach_a_grandchild(self):
        grandparent, parent, child = self._chain()

        # Priming the parent at depth 0 makes its cached set include the
        # grandparent's grant. This is the normal production ordering.
        self.assertTrue(apgs_has_permission(parent, PERM_A))

        # Correct single-level behaviour: the child inherits the parent's set,
        # which contains no grant of its own, so PERM_A must NOT be present.
        self.assertFalse(apgs_has_permission(child, PERM_A))

    def test_f5_parent_access_must_survive_a_child_first_evaluation(self):
        """Evaluation order must not change the parent's own decision.

        Building the child first caches the parent's set WITHOUT the
        grandparent's grants (the depth guard trips), which then wrongly
        *reduces* the parent's own access for the rest of the TTL.
        """
        grandparent, parent, child = self._chain()

        self.assertFalse(apgs_has_permission(child, PERM_A))
        # The parent itself must still hold the inherited grant.
        self.assertTrue(apgs_has_permission(parent, PERM_A))


class CacheInvalidationScopeTests(SecurityAuditTestBase):
    """
    F13 -- invalidation cannot clear every seller scope on LocMemCache.

    ``khatapro.settings`` configures ``LocMemCache``, which has no
    ``delete_pattern``.  ``rbac_service._invalidate_user_cache`` therefore takes
    its fallback branch and deletes only ``s0`` and ``s<seller_id or 0>``.  Its
    own docstring claims "we invalidate all seller scopes for the user", which
    is false on this backend.  A revoked grant therefore stays live in every
    other seller scope for the remainder of the 30s TTL.
    """

    def test_13_locmem_cache_really_lacks_delete_pattern(self):
        """Guard: the premise of F13 must hold on the configured backend."""
        self.assertFalse(hasattr(cache, "delete_pattern"))

    def test_f13_revoking_a_global_grant_must_not_survive_in_another_scope(self):
        """Global grant revocation must be immediately visible in every seller scope.

        Steps:
        1. Create a global override (seller=None) for the victim.
        2. Warm the cache in another seller scope (should return True).
        3. Delete the override and invalidate.
        4. Verify the cached result is gone in the other seller scope.
        """
        other_seller = Vendor.objects.create(
            owner=self.actor, name="Audit Vendor", subdomain="audit-vendor"
        )
        self.grant(self.victim, self.perm_a)

        # Warm the cache in the other seller scope.
        # The global override applies in any scope, so this should be True.
        self.assertTrue(
            apgs_has_permission(self.victim, PERM_A, seller_id=other_seller.id)
        )

        # Revoke the global grant through the canonical invalidation helper.
        UserPermissionOverride.objects.filter(user=self.victim).delete()
        _invalidate_user_cache(self.victim.id, seller_id=None)

        # Correct behaviour: access is gone in every seller scope.
        self.assertFalse(
            apgs_has_permission(self.victim, PERM_A, seller_id=other_seller.id)
        )

    def test_f13_seller_scoped_revocation_invalidates_only_that_seller(self):
        """Seller-specific revocation must invalidate that seller only."""
        owner_b = User.objects.create_user(
            email="owner_b@example.com", password="pass12345",
            username="owner_b", mobile="9810009101",
        )
        owner_c = User.objects.create_user(
            email="owner_c@example.com", password="pass12345",
            username="owner_c", mobile="9810009102",
        )
        seller_a = Vendor.objects.create(
            owner=self.actor, name="Seller A", subdomain="seller-a"
        )
        seller_b = Vendor.objects.create(
            owner=owner_b, name="Seller B", subdomain="seller-b"
        )
        seller_c = Vendor.objects.create(
            owner=owner_c, name="Seller C", subdomain="seller-c"
        )

        # Grant in seller A scope only
        self.grant(self.victim, self.perm_a, seller=seller_a)

        # Warm caches for all three sellers
        self.assertTrue(apgs_has_permission(self.victim, PERM_A, seller_id=seller_a.id))
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_b.id))
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_c.id))

        # Revoke the seller A grant and invalidate
        UserPermissionOverride.objects.filter(user=self.victim, seller_id=seller_a.id).delete()
        _invalidate_user_cache(self.victim.id, seller_id=seller_a.id)

        # Seller A should lose access; B and C should remain unchanged
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_a.id))
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_b.id))
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_c.id))

    def test_f13_global_revocation_invalidates_all_three_sellers(self):
        """Global revocation must invalidate seller A, B, and C simultaneously."""
        owner_b = User.objects.create_user(
            email="owner_b2@example.com", password="pass12345",
            username="owner_b2", mobile="9810009111",
        )
        owner_c = User.objects.create_user(
            email="owner_c2@example.com", password="pass12345",
            username="owner_c2", mobile="9810009112",
        )
        seller_a = Vendor.objects.create(
            owner=self.actor, name="Seller A2", subdomain="seller-a2"
        )
        seller_b = Vendor.objects.create(
            owner=owner_b, name="Seller B2", subdomain="seller-b2"
        )
        seller_c = Vendor.objects.create(
            owner=owner_c, name="Seller C2", subdomain="seller-c2"
        )

        # Global grant
        self.grant(self.victim, self.perm_a)

        # Warm caches
        self.assertTrue(apgs_has_permission(self.victim, PERM_A, seller_id=seller_a.id))
        self.assertTrue(apgs_has_permission(self.victim, PERM_A, seller_id=seller_b.id))
        self.assertTrue(apgs_has_permission(self.victim, PERM_A, seller_id=seller_c.id))

        # Revoke global grant
        UserPermissionOverride.objects.filter(user=self.victim).delete()
        _invalidate_user_cache(self.victim.id, seller_id=None)

        # All three sellers should lose access immediately
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_a.id))
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_b.id))
        self.assertFalse(apgs_has_permission(self.victim, PERM_A, seller_id=seller_c.id))


class F5RegressionTests(SecurityAuditTestBase):
    """
    Additional F5 regression tests per the production-readiness spec:
      3. grandchild evaluated
      4. seller-scoped inheritance
      5. global inheritance
      6. cache hit path
      7. cache miss path
    """

    def test_f5_grandchild_evaluation_does_not_inherit_grandparent(self):
        """Grandchild (depth 2) must not inherit grandparent grants."""
        grandparent = User.objects.create_user(
            email="gp@example.com", password="pass12345",
            username="gp", mobile="9810009011",
        )
        parent = User.objects.create_user(
            email="parent@example.com", password="pass12345",
            username="parent", mobile="9810009012",
        )
        parent.parent = grandparent
        parent.save(update_fields=["parent"])
        child = User.objects.create_user(
            email="child@example.com", password="pass12345",
            username="child", mobile="9810009013",
        )
        child.parent = parent
        child.save(update_fields=["parent"])
        grandchild = User.objects.create_user(
            email="gc@example.com", password="pass12345",
            username="gc", mobile="9810009014",
        )
        grandchild.parent = child
        grandchild.save(update_fields=["parent"])

        for u in (parent, child, grandchild):
            UserPermissionGraph.objects.create(
                user=u, role=None, seller=None, inherit_from_owner=True, is_active=True,
            )

        self.grant(grandparent, self.perm_a)

        # Parent gets the grant via single-level inheritance
        self.assertTrue(apgs_has_permission(parent, PERM_A))
        # Child gets parent's set (no grant of its own)
        self.assertFalse(apgs_has_permission(child, PERM_A))
        # Grandchild gets child's set (no grant of its own)
        self.assertFalse(apgs_has_permission(grandchild, PERM_A))

    def test_f5_seller_scoped_inheritance(self):
        """Inheritance must respect seller scoping — no cross-seller leakage."""
        owner_b = User.objects.create_user(
            email="owner_b3@example.com", password="pass12345",
            username="owner_b3", mobile="9810009121",
        )
        seller_a = Vendor.objects.create(
            owner=self.actor, name="Seller A3", subdomain="seller-a3"
        )
        seller_b = Vendor.objects.create(
            owner=owner_b, name="Seller B3", subdomain="seller-b3"
        )

        grandparent = User.objects.create_user(
            email="gp_seller3@example.com", password="pass12345",
            username="gp_seller3", mobile="9810009024",
            seller=seller_a,
        )
        parent = User.objects.create_user(
            email="parent_seller3@example.com", password="pass12345",
            username="parent_seller3", mobile="9810009025",
            seller=seller_a,
        )
        parent.parent = grandparent
        parent.save(update_fields=["parent"])
        child = User.objects.create_user(
            email="child_seller3@example.com", password="pass12345",
            username="child_seller3", mobile="9810009026",
            seller=seller_a,
        )
        child.parent = parent
        child.save(update_fields=["parent"])

        # Graphs only in seller_a scope
        for u in (parent, child):
            UserPermissionGraph.objects.create(
                user=u, role=None, seller=seller_a, inherit_from_owner=True, is_active=True,
            )

        # Grant in seller_a scope
        self.grant(grandparent, self.perm_a, seller=seller_a)

        # In seller_a scope, inheritance works
        self.assertTrue(apgs_has_permission(parent, PERM_A, seller_id=seller_a.id))
        self.assertFalse(apgs_has_permission(child, PERM_A, seller_id=seller_a.id))

        # In seller_b scope, the grant doesn't exist and neither does inheritance
        self.assertFalse(apgs_has_permission(parent, PERM_A, seller_id=seller_b.id))
        self.assertFalse(apgs_has_permission(child, PERM_A, seller_id=seller_b.id))

    def test_f5_global_inheritance(self):
        """Global (seller=None) graphs must inherit across all scopes."""
        grandparent = User.objects.create_user(
            email="gp_global@example.com", password="pass12345",
            username="gp_global", mobile="9810009031",
        )
        parent = User.objects.create_user(
            email="parent_global@example.com", password="pass12345",
            username="parent_global", mobile="9810009032",
        )
        parent.parent = grandparent
        parent.save(update_fields=["parent"])
        child = User.objects.create_user(
            email="child_global@example.com", password="pass12345",
            username="child_global", mobile="9810009033",
        )
        child.parent = parent
        child.save(update_fields=["parent"])

        for u in (parent, child):
            UserPermissionGraph.objects.create(
                user=u, role=None, seller=None, inherit_from_owner=True, is_active=True,
            )

        self.grant(grandparent, self.perm_a)

        # Global graphs apply in any seller scope
        self.assertTrue(apgs_has_permission(parent, PERM_A, seller_id=1))
        self.assertFalse(apgs_has_permission(child, PERM_A, seller_id=1))

    def test_f5_cache_hit_path(self):
        """Cache hit path must return consistent results without re-querying DB."""
        grandparent = User.objects.create_user(
            email="gp_cache@example.com", password="pass12345",
            username="gp_cache", mobile="9810009041",
        )
        parent = User.objects.create_user(
            email="parent_cache@example.com", password="pass12345",
            username="parent_cache", mobile="9810009042",
        )
        parent.parent = grandparent
        parent.save(update_fields=["parent"])

        for u in (parent,):
            UserPermissionGraph.objects.create(
                user=u, role=None, seller=None, inherit_from_owner=True, is_active=True,
            )

        self.grant(grandparent, self.perm_a)

        # First call populates cache
        result1 = apgs_has_permission(parent, PERM_A)
        self.assertTrue(result1)

        # Second call uses cache (same depth=0) — must be identical
        result2 = apgs_has_permission(parent, PERM_A)
        self.assertTrue(result2)

        # Child query is at depth=1 (different cache key) — must not use parent's cache
        child = User.objects.create_user(
            email="child_cache@example.com", password="pass12345",
            username="child_cache", mobile="9810009043",
        )
        child.parent = parent
        child.save(update_fields=["parent"])
        UserPermissionGraph.objects.create(
            user=child, role=None, seller=None, inherit_from_owner=True, is_active=True,
        )

        # Child must NOT see grandparent's grant (single-level only)
        result3 = apgs_has_permission(child, PERM_A)
        self.assertFalse(result3)

        # Parent must still have its grant (cache hit path unaffected)
        result4 = apgs_has_permission(parent, PERM_A)
        self.assertTrue(result4)

    def test_f5_cache_miss_path(self):
        """Cache miss path (fresh build) must produce same result as cache hit."""
        grandparent = User.objects.create_user(
            email="gp_miss@example.com", password="pass12345",
            username="gp_miss", mobile="9810009051",
        )
        parent = User.objects.create_user(
            email="parent_miss@example.com", password="pass12345",
            username="parent_miss", mobile="9810009052",
        )
        parent.parent = grandparent
        parent.save(update_fields=["parent"])
        child = User.objects.create_user(
            email="child_miss@example.com", password="pass12345",
            username="child_miss", mobile="9810009053",
        )
        child.parent = parent
        child.save(update_fields=["parent"])

        for u in (parent, child):
            UserPermissionGraph.objects.create(
                user=u, role=None, seller=None, inherit_from_owner=True, is_active=True,
            )

        self.grant(grandparent, self.perm_a)

        # Clear cache to force miss path
        cache.clear()

        # First calls are cache misses — must be correct
        self.assertTrue(apgs_has_permission(parent, PERM_A))
        self.assertFalse(apgs_has_permission(child, PERM_A))

        # Subsequent calls are cache hits — must agree
        self.assertTrue(apgs_has_permission(parent, PERM_A))
        self.assertFalse(apgs_has_permission(child, PERM_A))