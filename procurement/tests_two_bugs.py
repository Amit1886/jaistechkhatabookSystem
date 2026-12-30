"""
Isolated tests for Bug 2: Procurement Supplier Edit (/procurement/suppliers/<id>/edit/) vs Add (/app/suppliers/add/).
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from khataapp.models import Party

User = get_user_model()


class SupplierEditAndAddTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.delete("core_settings_registry_v1")
        cls.owner_a = User.objects.create_user(username="bug2_owner_a", email="b2a@example.com", password="Password@123", is_superuser=True, is_staff=True)
        cls.owner_b = User.objects.create_user(username="bug2_owner_b", email="b2b@example.com", password="Password@123", is_superuser=True, is_staff=True)
        cls.supplier = Party.objects.create(
            owner=cls.owner_a,
            name="Existing Supplier 365",
            mobile="9876543210",
            party_type="supplier",
        )

    def test_01_supplier_edit_renders_prepopulated_and_updates_same_id(self):
        client = Client()
        client.force_login(self.owner_a)
        url = reverse("procurement:supplier_edit", kwargs={"supplier_id": self.supplier.id})
        resp = client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Existing Supplier 365")

        before_count = Party.objects.count()
        post_resp = client.post(url, {"name": "Updated Supplier 365", "mobile": "9876543210"})
        self.assertEqual(post_resp.status_code, 302)
        self.assertEqual(Party.objects.count(), before_count)
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.name, "Updated Supplier 365")

    def test_02_cross_tenant_supplier_edit_returns_404(self):
        client = Client()
        client.force_login(self.owner_b)
        url = reverse("procurement:supplier_edit", kwargs={"supplier_id": self.supplier.id})
        resp = client.get(url)
        self.assertEqual(resp.status_code, 404)

    def test_03_app_supplier_add_still_works(self):
        client = Client()
        client.force_login(self.owner_a)
        url = reverse("khataapp:add_supplier")
        resp = client.get(url)
        print("DEBUG_EDIT_STATUS=", resp.status_code, "LOC=", resp.get("Location"))
        self.assertEqual(resp.status_code, 200)
