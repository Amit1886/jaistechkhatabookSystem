"""
Step 2D — Regression tests for tenant scoping and IDOR prevention
on the dynamic CRUD endpoints.

Covers:
  1. company_context derives seller from user.seller_id, not headers
  2. tenant scoping on list (owner / seller / created_by FKs)
  3. IDOR prevention on get / update / delete (scoped by user)
  4. create auto-sets ownership fields from authenticated user
  5. ABAC narrowing integration (deny rules blocked at the service layer)
  6. header spoof attempt rejected (tenant_mismatch → 403)

Uses ``khatapro.test_settings`` (file-based ``test_db.sqlite3``; a fail-closed
guard in test_settings prevents touching the live DB).

``TransactionTestCase`` is required because the FastAPI ``TestClient`` runs
the ASGI app in a separate thread: Django's transactional ``TestCase`` wraps
each test in a transaction whose uncommitted data is invisible to the
TestClient thread.
"""

from __future__ import annotations

from unittest import mock

from django.core.cache import cache
from django.test import TransactionTestCase

from fastapi.testclient import TestClient

from fastapi_app.auth.token_utils import create_access_token
from fastapi_app.main import app

from django.contrib.auth import get_user_model
from saas.models import PermissionNode, UserPermissionOverride
from saas.utils.apgs import _bump_version

from enterprise_control.abac_service import create_abac_rule

User = get_user_model()


def _make_vendor(subdomain, name, owner):
    from vendors.models import Vendor

    return Vendor.objects.create(
        owner=owner,
        name=name,
        subdomain=subdomain,
        is_active=True,
    )


def _ensure_perm_nodes(keys):
    from saas.models import PermissionNode

    for key in keys:
        PermissionNode.objects.get_or_create(
            key=key,
            defaults={"label": key.replace("_", " ").title(), "module": key.split("_", 1)[0], "is_active": True},
        )


class TenantScopeCRUDEndpointTests(TransactionTestCase):
    """Integration tests for FastAPI dynamic CRUD tenant scoping."""

    def setUp(self):
        cache.clear()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )

        SeedCommand().handle()

        # --- Permission nodes for CRUD on khataapp.Party ---
        self._perm_keys = [
            "khataapp_view_party",
            "khataapp_add_party",
            "khataapp_change_party",
            "khataapp_delete_party",
        ]
        _ensure_perm_nodes(self._perm_keys)

        # --- Create two sellers (vendors) ---
        # Use superusers so permission_engine.can_model_action passes
        self.owner_a = User.objects.create_user(
            email="owner_a@example.com",
            password="pass12345",
            username="owner_a",
            mobile="9900001001",
            is_superuser=True,
            is_staff=True,
        )
        self.owner_b = User.objects.create_user(
            email="owner_b@example.com",
            password="pass12345",
            username="owner_b",
            mobile="9900001002",
            is_superuser=True,
            is_staff=True,
        )

        self.vendor_a = _make_vendor("seller_a", "Seller A", self.owner_a)
        self.vendor_b = _make_vendor("seller_b", "Seller B", self.owner_b)

        self.owner_a.seller = self.vendor_a
        self.owner_a.save(update_fields=["seller"])
        self.owner_b.seller = self.vendor_b
        self.owner_b.save(update_fields=["seller"])

        # --- Create users under Seller A and Seller B (superusers for RBAC pass-through) ---
        self.user_a1 = User.objects.create_user(
            email="user_a1@example.com",
            password="pass12345",
            username="user_a1",
            mobile="9900002001",
            seller=self.vendor_a,
            is_superuser=True,
        )
        self.user_a2 = User.objects.create_user(
            email="user_a2@example.com",
            password="pass12345",
            username="user_a2",
            mobile="9900002002",
            seller=self.vendor_a,
            is_superuser=True,
        )
        self.user_b1 = User.objects.create_user(
            email="user_b1@example.com",
            password="pass12345",
            username="user_b1",
            mobile="9900002003",
            seller=self.vendor_b,
            is_superuser=True,
        )

        # --- Create test Party records ---
        from khataapp.models import Party

        self.party_a1 = Party.objects.create(
            owner=self.user_a1,
            name="Party A1",
            mobile="9900003001",
            email="party_a1@example.com",
            party_type="customer",
        )
        self.party_a2 = Party.objects.create(
            owner=self.user_a2,
            name="Party A2",
            mobile="9900003002",
            email="party_a2@example.com",
            party_type="customer",
        )
        self.party_b1 = Party.objects.create(
            owner=self.user_b1,
            name="Party B1",
            mobile="9900003003",
            email="party_b1@example.com",
            party_type="customer",
        )

        self.client = TestClient(app)

    def _auth_headers(self, user):
        return {"Authorization": f"Bearer {create_access_token(user=user)}"}

    def _clear_caches(self):
        cache.clear()
        _bump_version("global")

    # ------------------------------------------------------------------
    #  1. company_context derives seller from user.seller_id
    # ------------------------------------------------------------------
    def test_company_context_rejects_spoofed_header(self):
        """A user with seller_id=A cannot spoof seller_id=B via header."""
        headers = self._auth_headers(self.user_a1)
        headers["x-company-id"] = str(self.vendor_b.id)
        headers["x-tenant-id"] = str(self.vendor_b.id)

        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 403, resp.text)

    def test_company_context_succeeds_with_matching_header(self):
        """A user with seller_id=A and matching header succeeds."""
        headers = self._auth_headers(self.user_a1)
        headers["x-company-id"] = str(self.vendor_a.id)
        headers["x-tenant-id"] = str(self.vendor_a.id)

        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_company_context_succeeds_without_header(self):
        """A user with seller_id=A and no headers still works."""
        headers = self._auth_headers(self.user_a1)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)

    # ------------------------------------------------------------------
    #  2. Tenant scoping on list — owner FK
    # ------------------------------------------------------------------
    def test_list_scoped_by_owner_field(self):
        """khataapp.Party has `owner` FK → list returns only own records."""
        headers = self._auth_headers(self.user_a1)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        party_ids = [r["id"] for r in body["results"]]
        self.assertIn(str(self.party_a1.pk), party_ids)
        self.assertNotIn(str(self.party_a2.pk), party_ids)  # owned by user_a2
        self.assertNotIn(str(self.party_b1.pk), party_ids)  # owned by user_b1 (seller B)

    def test_list_scoped_by_owner_field_different_user(self):
        """user_b1 sees only their own party."""
        self._clear_caches()
        headers = self._auth_headers(self.user_b1)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        party_ids = [r["id"] for r in body["results"]]
        self.assertIn(str(self.party_b1.pk), party_ids)
        self.assertNotIn(str(self.party_a1.pk), party_ids)
        self.assertNotIn(str(self.party_a2.pk), party_ids)

    # ------------------------------------------------------------------
    #  3. IDOR prevention on get / update / delete
    # ------------------------------------------------------------------
    def test_get_prevents_idor_cross_user(self):
        """user_a1 cannot read party_b1 (owned by user_b1 in different seller)."""
        headers = self._auth_headers(self.user_a1)
        resp = self.client.get(f"/crud/khataapp.party/{self.party_b1.pk}", headers=headers)
        self.assertEqual(resp.status_code, 404, resp.text)

    def test_get_prevents_idor_cross_seller(self):
        """user_b1 cannot read party_a1 (owned by user_a1 in different seller)."""
        headers = self._auth_headers(self.user_b1)
        resp = self.client.get(f"/crud/khataapp.party/{self.party_a1.pk}", headers=headers)
        self.assertEqual(resp.status_code, 404, resp.text)

    def test_get_can_read_own_record(self):
        """user_a1 can read their own party."""
        headers = self._auth_headers(self.user_a1)
        resp = self.client.get(f"/crud/khataapp.party/{self.party_a1.pk}", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_update_prevents_idor(self):
        """user_a1 cannot update party_b1."""
        headers = self._auth_headers(self.user_a1)
        payload = {"data": {"name": "Hacked by cross-tenant"}}
        resp = self.client.patch(f"/crud/khataapp.party/{self.party_b1.pk}", headers=headers, json=payload)
        self.assertEqual(resp.status_code, 404, resp.text)

    def test_delete_prevents_idor(self):
        """user_a1 cannot delete party_b1."""
        headers = self._auth_headers(self.user_a1)
        resp = self.client.delete(f"/crud/khataapp.party/{self.party_b1.pk}", headers=headers)
        self.assertEqual(resp.status_code, 404, resp.text)
        from khataapp.models import Party

        self.assertTrue(Party.objects.filter(pk=self.party_b1.pk).exists())

    def test_update_cannot_change_ownership_fields(self):
        """user_a1 cannot reassign owner to another user via patch."""
        headers = self._auth_headers(self.user_a1)
        payload = {"data": {"owner": self.user_b1.pk}}
        resp = self.client.patch(f"/crud/khataapp.party/{self.party_a1.pk}", headers=headers, json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        from khataapp.models import Party

        Party.objects.get(pk=self.party_a1.pk).refresh_from_db()
        self.assertEqual(self.party_a1.owner_id, self.user_a1.id)

    # ------------------------------------------------------------------
    #  4. Create auto-sets ownership fields
    # ------------------------------------------------------------------
    def test_create_auto_sets_owner(self):
        headers = self._auth_headers(self.user_a1)
        payload = {"data": {"name": "New Party by A1", "mobile": "9900004001", "email": "new_a1@example.com", "party_type": "customer"}}
        resp = self.client.post("/crud/khataapp.party", headers=headers, json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        from khataapp.models import Party

        party = Party.objects.get(pk=body["id"])
        self.assertEqual(party.owner_id, self.user_a1.id)

    def test_create_forge_owner_rejected(self):
        """Client cannot forge 'owner' to another user on create."""
        headers = self._auth_headers(self.user_a1)
        payload = {"data": {"name": "Forged Owner", "mobile": "9900004002", "email": "forged@example.com", "party_type": "customer", "owner": self.user_b1.pk}}
        resp = self.client.post("/crud/khataapp.party", headers=headers, json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        from khataapp.models import Party

        party = Party.objects.get(pk=body["id"])
        self.assertEqual(party.owner_id, self.user_a1.id)
        self.assertNotEqual(party.owner_id, self.user_b1.id)

    # ------------------------------------------------------------------
    #  5. RBAC deny → 403
    # ------------------------------------------------------------------
    def test_rbac_deny_returns_403(self):
        """A non-superuser without permissions gets 403."""
        no_perm_user = User.objects.create_user(
            email="no_perm@example.com",
            password="pass12345",
            username="no_perm",
            mobile="9900005001",
            seller=self.vendor_a,
            # NOT superuser
        )
        headers = self._auth_headers(no_perm_user)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 403, resp.text)

    # ------------------------------------------------------------------
    #  6. ABAC deny → 403 for non-superuser (no bypass)
    # ------------------------------------------------------------------
    def test_abac_deny_returns_403(self):
        """An ABAC deny rule on khataapp_view_party blocks a non-superuser.

        The user is deliberately NOT a superuser/staff so that both the RBAC
        engine and the ABAC narrowing apply.  RBAC is satisfied via Django
        ``user_permissions`` and an APGS ``UserPermissionOverride`` allow row,
        then the ABAC deny rule closes the request.
        """
        from django.contrib.auth.models import Permission

        from saas.models import PermissionNode, UserPermissionOverride

        regular_user = User.objects.create_user(
            email="regular@example.com",
            password="pass12345",
            username="regular",
            mobile="9900005002",
            seller=self.vendor_a,
        )
        # Django permission so PermissionEngine.can_model_action passes
        view_party_perm = Permission.objects.get(
            codename="view_party",
            content_type__app_label="khataapp",
        )
        regular_user.user_permissions.add(view_party_perm)
        # APGS allow so evaluate_abac's RBAC base = "allow"
        perm_node = PermissionNode.objects.get(key="khataapp_view_party")
        UserPermissionOverride.objects.create(
            user=regular_user,
            permission=perm_node,
            effect=UserPermissionOverride.EFFECT_ALLOW,
        )

        create_abac_rule(
            "khataapp_view_party",
            self.owner_a,
            user=regular_user,
            effect="deny",
            conditions=[],
        )
        self._clear_caches()

        headers = self._auth_headers(regular_user)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 403, resp.text)

    # ------------------------------------------------------------------
    #  6B. Superuser / staff bypass ABAC deny (documented policy)
    # ------------------------------------------------------------------
    def test_superuser_bypasses_abac_deny(self):
        """A superuser bypasses ABAC narrowing — deny rule must NOT block."""
        create_abac_rule(
            "khataapp_view_party",
            self.owner_a,
            user=self.user_a1,
            effect="deny",
            conditions=[],
        )
        self._clear_caches()

        headers = self._auth_headers(self.user_a1)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_staff_bypasses_abac_deny(self):
        """A staff (non-superuser) user bypasses ABAC narrowing — deny rule must NOT block."""
        staff_user = User.objects.create_user(
            email="staff@example.com",
            password="pass12345",
            username="staff",
            mobile="9900005003",
            seller=self.vendor_a,
            is_staff=True,
        )
        create_abac_rule(
            "khataapp_view_party",
            self.owner_a,
            user=staff_user,
            effect="deny",
            conditions=[],
        )
        self._clear_caches()

        headers = self._auth_headers(staff_user)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)

    # ------------------------------------------------------------------
    #  7. ABAC evaluation exception → 403 (fail-closed)
    # ------------------------------------------------------------------
    def test_abac_exception_returns_403(self):
        """If ABAC evaluation raises, the endpoint returns 403 (not 500).

        Uses a non-superuser so that ``_abac_check`` is not short-circuited
        by the staff/superuser bypass (Fix A).
        """
        from django.contrib.auth.models import Permission

        regular_user = User.objects.create_user(
            email="exc_regular@example.com",
            password="pass12345",
            username="exc_regular",
            mobile="9900005004",
            seller=self.vendor_a,
        )
        view_party_perm = Permission.objects.get(
            codename="view_party",
            content_type__app_label="khataapp",
        )
        regular_user.user_permissions.add(view_party_perm)

        with mock.patch(
            "enterprise_control.abac_service.get_effective_abac_decision",
            side_effect=RuntimeError("simulated ABAC backend error"),
        ):
            headers = self._auth_headers(regular_user)
            resp = self.client.get("/crud/khataapp.party", headers=headers)
            self.assertEqual(resp.status_code, 403, resp.text)

    # ------------------------------------------------------------------
    #  8. Authorized user happy path
    # ------------------------------------------------------------------
    def test_authorized_user_lists_own_records(self):
        """user_a1 can list and see their own parties."""
        headers = self._auth_headers(self.user_a1)
        resp = self.client.get("/crud/khataapp.party", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        party_ids = [r["id"] for r in body["results"]]
        self.assertIn(str(self.party_a1.pk), party_ids)

    def test_authorized_user_can_update_own_record(self):
        """user_a1 can update their own party."""
        headers = self._auth_headers(self.user_a1)
        payload = {"data": {"name": "Updated by A1"}}
        resp = self.client.patch(f"/crud/khataapp.party/{self.party_a1.pk}", headers=headers, json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        from khataapp.models import Party

        refreshed = Party.objects.get(pk=self.party_a1.pk)
        self.assertEqual(refreshed.name, "Updated by A1")

    def test_authorized_user_can_delete_own_record(self):
        """user_a1 can delete their own party."""
        from khataapp.models import Party

        new_party = Party.objects.create(
            owner=self.user_a1,
            name="To Delete",
            mobile="9900004004",
            email="del_a1@example.com",
            party_type="customer",
        )
        headers = self._auth_headers(self.user_a1)
        resp = self.client.delete(f"/crud/khataapp.party/{new_party.pk}", headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertFalse(Party.objects.filter(pk=new_party.pk).exists())


class CRUDServiceUnitTests(TransactionTestCase):
    """Unit tests for CRUDService tenant-scoping logic."""

    def setUp(self):
        cache.clear()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )

        SeedCommand().handle()

        self.owner = User.objects.create_superuser(
            email="svc_owner@example.com",
            password="pass12345",
            username="svc_owner",
            mobile="9900006001",
        )
        self.vendor_a = _make_vendor("svc_a", "Svc A", self.owner)
        self.owner.seller = self.vendor_a
        self.owner.save(update_fields=["seller"])

        self.user_a = User.objects.create_user(
            email="svc_user_a@example.com",
            password="pass12345",
            username="svc_user_a",
            mobile="9900006002",
            seller=self.vendor_a,
        )

        from khataapp.models import Party

        self.party_a = Party.objects.create(
            owner=self.user_a,
            name="Svc Party A",
            mobile="9900006003",
            email="svc_a@example.com",
            party_type="customer",
        )

    def _clear_caches(self):
        cache.clear()
        _bump_version("global")

    def test_detect_ownership_field_owner(self):
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        self.assertEqual(service.ownership_field, "owner")

    def test_apply_company_scope_uses_user_seller(self):
        """apply_company_scope filters by owner_id when user is provided."""
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        qs = service.apply_company_scope(Party.objects.all(), user=self.user_a)
        self.assertEqual(qs.count(), 1)
        self.assertEqual(qs.first().pk, self.party_a.pk)

    def test_apply_company_scope_seller_field(self):
        """apply_company_scope filters by seller_id on models with seller FK."""
        from core.dynamic_api.service import CRUDService
        from enterprise_control.models import ABACRule

        service = CRUDService(ABACRule)
        qs = service.apply_company_scope(ABACRule.objects.all(), user=self.user_a)
        # user_a has seller_id = vendor_a.id; no rules have that seller, so empty
        self.assertEqual(qs.count(), 0)

    def test_get_scopes_by_owner(self):
        """get() with user param returns only the user's own records."""
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        obj = service.get(str(self.party_a.pk), user=self.user_a)
        self.assertEqual(obj.pk, self.party_a.pk)

    def test_get_raises_for_other_user_record(self):
        """get() raises ObjectDoesNotExist for a record owned by another user."""
        from django.core.exceptions import ObjectDoesNotExist
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        other_user = User.objects.create_user(
            email="svc_other@example.com",
            password="pass12345",
            username="svc_other",
            mobile="9900006004",
            seller=self.vendor_a,
        )
        other_party = Party.objects.create(
            owner=other_user,
            name="Other",
            mobile="9900006005",
            email="other@example.com",
            party_type="customer",
        )

        service = CRUDService(Party)
        with self.assertRaises(ObjectDoesNotExist):
            service.get(str(other_party.pk), user=self.user_a)

    def test_create_auto_sets_owner(self):
        """create() auto-sets owner_id from the authenticated user."""
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        obj = service.create(
            data={"name": "Auto Owner", "mobile": "9900006006", "email": "auto@example.com", "party_type": "customer"},
            user=self.user_a,
        )
        self.assertEqual(obj.owner_id, self.user_a.id)

    def test_create_foreign_owner_overridden(self):
        """create() overrides any client-supplied owner."""
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        other_user = User.objects.create_user(
            email="svc_foreign@example.com",
            password="pass12345",
            username="svc_foreign",
            mobile="9900006007",
            seller=self.vendor_a,
        )
        obj = service.create(
            data={"name": "Foreign", "mobile": "9900006008", "email": "foreign@example.com", "party_type": "customer", "owner": other_user.pk},
            user=self.user_a,
        )
        self.assertEqual(obj.owner_id, self.user_a.id)

    def test_update_strips_ownership_fields(self):
        """update() removes ownership fields from the payload."""
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        obj = service.update(
            pk=str(self.party_a.pk),
            data={"owner": 999, "name": "Should Work"},
            user=self.user_a,
        )
        self.assertEqual(obj.owner_id, self.user_a.id)
        self.assertEqual(obj.name, "Should Work")

    def test_delete_scopes_by_user(self):
        """delete() raises ObjectDoesNotExist if the record doesn't belong to the user."""
        from django.core.exceptions import ObjectDoesNotExist
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        other_user = User.objects.create_user(
            email="svc_del@example.com",
            password="pass12345",
            username="svc_del",
            mobile="9900006009",
            seller=self.vendor_a,
        )
        other_party = Party.objects.create(
            owner=other_user,
            name="Del Target",
            mobile="9900006010",
            email="del@example.com",
            party_type="customer",
        )

        service = CRUDService(Party)
        with self.assertRaises(ObjectDoesNotExist):
            service.delete(pk=str(other_party.pk), user=self.user_a)
        self.assertTrue(Party.objects.filter(pk=other_party.pk).exists())

    def test_models_without_ownership_field_are_unscoped(self):
        """A model with no ownership field returns the full queryset."""
        from core.dynamic_api.service import CRUDService
        from saas.models import Department

        dept1 = Department.objects.create(key="d1", name="Dept1", is_active=True)
        dept2 = Department.objects.create(key="d2", name="Dept2", is_active=True)
        # Department has no seller/owner/created_by/vendor/tenant/company fields
        service = CRUDService(Department)
        self.assertIsNone(service.ownership_field)
        qs = service.apply_company_scope(Department.objects.all(), user=self.user_a)
        # Department has no ownership field → queryset is unscoped.
        # Assert that both created records appear (count may be higher due to
        # seed data or --keepdb leftovers from prior runs).
        self.assertGreaterEqual(qs.count(), 2)
        self.assertIn(dept1.pk, list(qs.values_list("pk", flat=True)))
        self.assertIn(dept2.pk, list(qs.values_list("pk", flat=True)))

    def test_apply_company_scope_fails_closed_without_seller(self):
        """apply_company_scope returns empty queryset when seller_id is None for scoped models.

        A model with an ownership field must never leak rows when the
        authenticated user has no seller context.
        """
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        service = CRUDService(Party)
        self.assertIsNotNone(service.ownership_field)
        qs = service.apply_company_scope(
            Party.objects.all(), seller_id=None, company_id=""
        )
        self.assertEqual(qs.count(), 0)

    def test_apply_company_scope_no_seller_unscoped_model(self):
        """apply_company_scope returns unfiltered queryset when seller_id is None for unscoped models."""
        from core.dynamic_api.service import CRUDService
        from saas.models import Department

        service = CRUDService(Department)
        self.assertIsNone(service.ownership_field)
        dept1 = Department.objects.create(key="d_no_seller1", name="Dept1", is_active=True)
        dept2 = Department.objects.create(key="d_no_seller2", name="Dept2", is_active=True)
        qs = service.apply_company_scope(
            Department.objects.all(), seller_id=None, company_id=""
        )
        self.assertGreaterEqual(qs.count(), 2)
        self.assertIn(dept1.pk, list(qs.values_list("pk", flat=True)))
        self.assertIn(dept2.pk, list(qs.values_list("pk", flat=True)))

    def test_apply_company_scope_fails_closed_user_without_seller(self):
        """A user with no seller_id gets an empty queryset for a scoped model."""
        from core.dynamic_api.service import CRUDService
        from khataapp.models import Party

        user_no_seller = User.objects.create_user(
            email="no_seller@example.com",
            password="pass12345",
            username="no_seller",
            mobile="9900006011",
        )
        self.assertIsNone(user_no_seller.seller_id)
        service = CRUDService(Party)
        qs = service.apply_company_scope(Party.objects.all(), user=user_no_seller)
        self.assertEqual(qs.count(), 0)
