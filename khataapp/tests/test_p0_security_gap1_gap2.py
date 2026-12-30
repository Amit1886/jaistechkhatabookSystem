"""
P0 Security Tests — GAP-1 and GAP-2
=====================================
GAP-1: Ownerless Party / Transaction cross-tenant exposure via owner__isnull=True fallback.
GAP-2: AttributeError in procurement API due to `permissions.PermissionDenied` (non-existent).

Run:
    python manage.py test khataapp.tests.test_p0_security_gap1_gap2 -v 2
"""
import shutil
import os
import tempfile

import django
from django.conf import settings
from django.test import TestCase, Client, RequestFactory, override_settings
from django.contrib.auth import get_user_model

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_user(username, password="pass1234!", is_superuser=False):
    from django.utils import timezone
    from billing.models import Plan, Subscription
    from khataapp.models import UserProfile

    u = User.objects.create_user(username=username, password=password, email=f"{username}@test.local")
    if is_superuser:
        u.is_superuser = True
        u.is_staff = True
        u.save(update_fields=["is_superuser", "is_staff"])
    else:
        UserProfile.objects.get_or_create(user=u)
        plan, _ = Plan.objects.get_or_create(
            name="Test Pro Plan",
            defaults={"price": 999, "price_monthly": 999, "price_yearly": 9999, "trial_days": 0, "active": True},
        )
        Subscription.objects.get_or_create(
            user=u,
            defaults={"plan": plan, "status": "active", "start_date": timezone.now()},
        )
    return u


# ---------------------------------------------------------------------------
# GAP-1 Tests
# ---------------------------------------------------------------------------

class TestGap1OwnerlessPartyAccess(TestCase):
    """
    After the fix, non-superuser tenants must receive HTTP 404 for any party
    or transaction they do not own — including the five legacy ownerless records.
    Superusers must continue to receive HTTP 200.
    """

    def setUp(self):
        from khataapp.models import Party, Transaction
        import datetime

        self.client = Client()

        # Tenant A — normal non-superuser
        self.user_a = _make_user("tenant_a_gap1")
        # Superuser
        self.superuser = _make_user("superuser_gap1", is_superuser=True)

        # Create an owned party for tenant A
        self.owned_party = Party.objects.create(
            name="Tenant A Customer",
            party_type="customer",
            owner=self.user_a,
        )

        # Create an ownerless party (simulates the legacy records)
        self.ownerless_party = Party.objects.create(
            name="Ownerless Demo Party",
            party_type="customer",
            owner=None,
        )

        # Create a transaction linked to the ownerless party
        self.ownerless_txn = Transaction.objects.create(
            party=self.ownerless_party,
            amount=100,
            txn_type="credit",
            date=datetime.date.today(),
        )

        # Create a transaction linked to the owned party (for positive test)
        self.owned_txn = Transaction.objects.create(
            party=self.owned_party,
            amount=50,
            txn_type="debit",
            date=datetime.date.today(),
        )

    # --- Party view tests ---

    def test_tenant_a_cannot_access_ownerless_party(self):
        """Non-superuser gets 404 for ownerless party (GAP-1 fix)."""
        self.client.force_login(self.user_a)
        resp = self.client.get(f"/app/party/view/{self.ownerless_party.id}/")
        self.assertEqual(resp.status_code, 404,
            f"Expected 404 for ownerless party, got {resp.status_code}")

    def test_tenant_a_can_access_own_party(self):
        """Non-superuser can access their own party — positive control."""
        self.client.force_login(self.user_a)
        resp = self.client.get(f"/app/party/view/{self.owned_party.id}/")
        self.assertIn(resp.status_code, [200, 302],
            f"Expected 200/302 for own party, got {resp.status_code}")

    def test_superuser_can_access_ownerless_party(self):
        """Superuser must still be able to access any party (superuser path unchanged)."""
        self.client.force_login(self.superuser)
        resp = self.client.get(f"/app/party/view/{self.ownerless_party.id}/")
        self.assertIn(resp.status_code, [200, 302],
            f"Superuser expected 200, got {resp.status_code}")

    # --- Transaction view tests ---

    def test_tenant_a_cannot_access_transaction_linked_to_ownerless_party(self):
        """Non-superuser gets 404 for transaction linked to ownerless party (GAP-1 fix)."""
        self.client.force_login(self.user_a)
        resp = self.client.get(f"/app/transactions/view/{self.ownerless_txn.id}/")
        self.assertEqual(resp.status_code, 404,
            f"Expected 404 for ownerless txn, got {resp.status_code}")

    def test_tenant_a_can_access_own_transaction(self):
        """Non-superuser can access their own transaction — positive control."""
        self.client.force_login(self.user_a)
        resp = self.client.get(f"/app/transactions/view/{self.owned_txn.id}/")
        self.assertIn(resp.status_code, [200, 302],
            f"Expected 200/302 for own txn, got {resp.status_code}")

    def test_superuser_can_access_ownerless_transaction(self):
        """Superuser must still access transactions for ownerless parties."""
        self.client.force_login(self.superuser)
        resp = self.client.get(f"/app/transactions/view/{self.ownerless_txn.id}/")
        self.assertIn(resp.status_code, [200, 302],
            f"Superuser expected 200 for ownerless txn, got {resp.status_code}")

    def test_unauthenticated_redirects_for_party_view(self):
        """Unauthenticated users must be redirected (login_required)."""
        resp = self.client.get(f"/app/party/view/{self.ownerless_party.id}/")
        self.assertIn(resp.status_code, [302, 301],
            f"Unauthenticated expected redirect, got {resp.status_code}")


# ---------------------------------------------------------------------------
# GAP-2 Tests
# ---------------------------------------------------------------------------

class TestGap2ProcurementApiPermission(TestCase):
    """
    After the fix, cross-tenant access to supplier/supplier-product detail
    endpoints must return HTTP 403, not HTTP 500 (AttributeError).
    """

    def setUp(self):
        try:
            from khataapp.models import Party
            from procurement.models import SupplierProduct
            from commerce.models import Product
        except ImportError as e:
            self.skipTest(f"Import failed — module missing: {e}")
            return

        from rest_framework.test import APIClient

        self.client_a = APIClient()
        self.client_b = APIClient()

        self.user_a = _make_user("tenant_a_gap2")
        self.user_b = _make_user("tenant_b_gap2")

        # Create a supplier owned by user_a
        self.supplier_a = Party.objects.create(
            name="Supplier of A",
            party_type="supplier",
            owner=self.user_a,
        )

        # Create a product owned by user_a
        self.product_a = Product.objects.create(
            name="Test Product GAP2",
            owner=self.user_a,
            price=100,
            stock=10,
        )

        # Create SupplierProduct owned by user_a
        self.sp_a = SupplierProduct.objects.create(
            supplier=self.supplier_a,
            product=self.product_a,
            owner=self.user_a,
        )

        self.client_a.force_authenticate(user=self.user_a)
        self.client_b.force_authenticate(user=self.user_b)

    def _get_supplier_detail_url(self, supplier_id):
        from django.urls import reverse
        try:
            return reverse("api_supplier_detail", kwargs={"pk": supplier_id})
        except Exception:
            return f"/api/suppliers/{supplier_id}/"

    def _get_sp_detail_url(self, sp_id):
        from django.urls import reverse
        try:
            return reverse("api_supplier_product_detail", kwargs={"pk": sp_id})
        except Exception:
            return f"/api/supplier-products/{sp_id}/"

    def test_cross_tenant_supplier_get_returns_403_not_500(self):
        """User B accessing User A's supplier must get 403, not 500 (AttributeError)."""
        url = self._get_supplier_detail_url(self.supplier_a.id)
        resp = self.client_b.get(url)
        self.assertNotEqual(resp.status_code, 500,
            f"Got HTTP 500 — AttributeError not fixed! Status: {resp.status_code}")
        self.assertIn(resp.status_code, [403, 404],
            f"Expected 403/404 for cross-tenant supplier GET, got {resp.status_code}")

    def test_cross_tenant_supplier_put_returns_403_not_500(self):
        """User B PUT on User A's supplier must get 403, not 500."""
        url = self._get_supplier_detail_url(self.supplier_a.id)
        resp = self.client_b.put(url, {"name": "Hacked", "party_type": "supplier"}, format="json")
        self.assertNotEqual(resp.status_code, 500,
            f"Got HTTP 500 — AttributeError not fixed! Status: {resp.status_code}")
        self.assertIn(resp.status_code, [403, 404],
            f"Expected 403/404 for cross-tenant supplier PUT, got {resp.status_code}")

    def test_cross_tenant_supplier_delete_returns_403_not_500(self):
        """User B DELETE on User A's supplier must get 403, not 500."""
        url = self._get_supplier_detail_url(self.supplier_a.id)
        resp = self.client_b.delete(url)
        self.assertNotEqual(resp.status_code, 500,
            f"Got HTTP 500 — AttributeError not fixed! Status: {resp.status_code}")
        self.assertIn(resp.status_code, [403, 404],
            f"Expected 403/404 for cross-tenant supplier DELETE, got {resp.status_code}")

    def test_no_attribute_error_on_cross_tenant_access(self):
        """Accessing cross-tenant supplier must NEVER raise AttributeError (GAP-2 fix)."""
        url = self._get_supplier_detail_url(self.supplier_a.id)
        try:
            resp = self.client_b.get(url)
            # Should be 403 or 404 — anything is better than 500
            self.assertNotEqual(resp.status_code, 500,
                "AttributeError still present — PermissionDenied not fixed!")
        except AttributeError as e:
            self.fail(f"AttributeError raised directly: {e}")

    def test_authorized_supplier_get_returns_200(self):
        """Owner of supplier must receive 200 — positive control."""
        url = self._get_supplier_detail_url(self.supplier_a.id)
        resp = self.client_a.get(url)
        self.assertIn(resp.status_code, [200, 302],
            f"Owner expected 200 for own supplier, got {resp.status_code}")

    def test_cross_tenant_supplier_product_get_returns_403_not_500(self):
        """User B accessing User A's SupplierProduct must get 403, not 500."""
        if not self.sp_a:
            self.skipTest("SupplierProduct fixture not created.")
        url = self._get_sp_detail_url(self.sp_a.id)
        resp = self.client_b.get(url)
        self.assertNotEqual(resp.status_code, 500,
            f"Got HTTP 500 — AttributeError not fixed! Status: {resp.status_code}")
        self.assertIn(resp.status_code, [403, 404],
            f"Expected 403/404 for cross-tenant SupplierProduct GET, got {resp.status_code}")

    def test_cross_tenant_supplier_product_put_returns_403_not_500(self):
        """User B PUT on User A's SupplierProduct must get 403, not 500."""
        if not self.sp_a:
            self.skipTest("SupplierProduct fixture not created.")
        url = self._get_sp_detail_url(self.sp_a.id)
        resp = self.client_b.put(url, {"unit_price": 1}, format="json")
        self.assertNotEqual(resp.status_code, 500,
            f"Got HTTP 500 — AttributeError not fixed! Status: {resp.status_code}")
        self.assertIn(resp.status_code, [403, 404],
            f"Expected 403/404 for cross-tenant SupplierProduct PUT, got {resp.status_code}")

    def test_cross_tenant_supplier_product_delete_returns_403_not_500(self):
        """User B DELETE on User A's SupplierProduct must get 403, not 500."""
        if not self.sp_a:
            self.skipTest("SupplierProduct fixture not created.")
        url = self._get_sp_detail_url(self.sp_a.id)
        resp = self.client_b.delete(url)
        self.assertNotEqual(resp.status_code, 500,
            f"Got HTTP 500 — AttributeError not fixed! Status: {resp.status_code}")
        self.assertIn(resp.status_code, [403, 404],
            f"Expected 403/404 for cross-tenant SupplierProduct DELETE, got {resp.status_code}")
