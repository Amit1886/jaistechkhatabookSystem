import os
import django
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from commerce.models import Product, Category
from core_settings.models import CompanySettings
from accounts.models import UserProfile

User = get_user_model()

class ProductActionButtonsTest(TestCase):
    def setUp(self):
        self.company = CompanySettings.objects.create(company_name="Test Corp")
        
        # Admin user (can edit and delete)
        self.admin_user = User.objects.create_user(
            username="admin_test",
            email="admin_test@example.com",
            password="password123",
            role="state_admin"
        )
        self.admin_profile = UserProfile.objects.create(
            user=self.admin_user,
            company=self.company,
            role="ADMIN"
        )

        # Viewer user (cannot edit or delete)
        self.viewer_user = User.objects.create_user(
            username="viewer_test",
            email="viewer_test@example.com",
            password="password123",
            role="customer"
        )
        self.viewer_profile = UserProfile.objects.create(
            user=self.viewer_user,
            company=self.company,
            role="STAFF"
        )

        # Other company user (for tenant isolation test)
        self.other_company = CompanySettings.objects.create(company_name="Other Corp")
        self.other_user = User.objects.create_user(
            username="other_test",
            email="other_test@example.com",
            password="password123",
            role="state_admin"
        )
        UserProfile.objects.create(
            user=self.other_user,
            company=self.other_company,
            role="ADMIN"
        )

        # Create products
        self.category = Category.objects.create(name="Electronics", owner=self.admin_user)
        self.product = Product.objects.create(
            name="Wireless Mouse",
            sku="WM-001",
            price=499.00,
            stock=50,
            category=self.category,
            owner=self.admin_user
        )

        self.other_product = Product.objects.create(
            name="Other Company Product",
            sku="OCP-001",
            price=1999.00,
            stock=10,
            owner=self.other_user
        )

        self.client = Client()

    def test_product_list_renders_crm_standard_action_buttons_for_admin(self):
        """Admin should see View (primary), Edit (secondary), and Delete (danger) outline buttons."""
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("commerce:product_list"))
        self.assertEqual(response.status_code, 200)

        content = response.content.decode("utf-8")

        # Verify View button (CRM pattern: btn btn-outline-primary btn-sm with bi-eye)
        view_url = reverse("commerce:product_detail", kwargs={"id": self.product.id})
        self.assertIn(view_url, content)
        self.assertIn('btn btn-outline-primary btn-sm', content)
        self.assertIn('bi bi-eye', content)
        self.assertIn('title="View"', content)

        # Verify Edit button (CRM pattern: btn btn-outline-secondary btn-sm with bi-pencil)
        edit_url = reverse("commerce:product_edit", kwargs={"pk": self.product.id})
        self.assertIn(edit_url, content)
        self.assertIn('btn btn-outline-secondary btn-sm', content)
        self.assertIn('bi bi-pencil', content)
        self.assertIn('title="Edit"', content)

        # Verify Delete button (CRM pattern: btn btn-outline-danger btn-sm with bi-trash & data-confirm)
        delete_url = reverse("commerce:product_delete", kwargs={"pk": self.product.id})
        self.assertIn(delete_url, content)
        self.assertIn('btn btn-outline-danger btn-sm', content)
        self.assertIn('bi bi-trash', content)
        self.assertIn('title="Delete"', content)
        self.assertIn('data-confirm', content)

        # Verify container class matches CRM standard
        self.assertIn('d-flex gap-1 justify-content-end align-items-center', content)

        # Verify old dropdown Actions button is GONE
        self.assertNotIn('dropdown-toggle">Actions</button>', content)

    def test_permission_guard_hides_edit_and_delete_for_viewer(self):
        """View-only user should only see View button, NOT Edit or Delete."""
        viewer_product = Product.objects.create(
            name="Viewer Product",
            sku="VP-001",
            price=299.00,
            stock=20,
            owner=self.viewer_user
        )

        self.client.force_login(self.viewer_user)
        response = self.client.get(reverse("commerce:product_list"))
        self.assertEqual(response.status_code, 200)

        content = response.content.decode("utf-8")
        view_url = reverse("commerce:product_detail", kwargs={"id": viewer_product.id})
        self.assertIn(view_url, content)
        self.assertIn('btn btn-outline-primary btn-sm', content)

        # Should NOT have edit or delete
        edit_url = reverse("commerce:product_edit", kwargs={"pk": viewer_product.id})
        delete_url = reverse("commerce:product_delete", kwargs={"pk": viewer_product.id})
        self.assertNotIn(edit_url, content)
        self.assertNotIn(delete_url, content)
        self.assertNotIn('btn-outline-danger', content)

    def test_tenant_isolation(self):
        """User cannot see other users' / companies' products."""
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("commerce:product_list"))
        content = response.content.decode("utf-8")
        self.assertIn("Wireless Mouse", content)
        self.assertNotIn("Other Company Product", content)

    def test_view_action_opens_product_detail(self):
        """Clicking view url returns product detail page successfully."""
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("commerce:product_detail", kwargs={"id": self.product.id}))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Wireless Mouse", response.content.decode("utf-8"))

    def test_edit_action_opens_product_edit(self):
        """Clicking edit url returns product edit page successfully."""
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("commerce:product_edit", kwargs={"pk": self.product.id}))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Wireless Mouse", response.content.decode("utf-8"))

    def test_delete_action_performs_deletion(self):
        """Submitting delete form deletes product and redirects."""
        self.client.force_login(self.admin_user)
        prod_id = self.product.id
        response = self.client.post(reverse("commerce:product_delete", kwargs={"pk": prod_id}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Product.objects.filter(id=prod_id).exists())
