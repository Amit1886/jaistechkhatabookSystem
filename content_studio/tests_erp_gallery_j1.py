from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from content_studio.erp_catalogue import ERP_CATEGORIES, ERP_DEPARTMENTS, ERP_VARIANTS

User = get_user_model()


class ErpGalleryJ1Tests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="j1_user", email="j1@example.com", password="pw", is_superuser=True, is_staff=True)

    def test_catalogue_has_6_departments_43_categories_5_variants(self):
        self.assertEqual(len(ERP_DEPARTMENTS), 6)
        self.assertEqual(len(ERP_CATEGORIES), 43)
        self.assertEqual(len(ERP_VARIANTS), 5)

    def test_gallery_renders_erp_navigation_and_preserves_restaurant_food(self):
        self.client.force_login(self.user)
        url = reverse("content_studio:template_list")
        resp = self.client.get(url + "?type=designs&cat=restaurant-food")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"erpGalleryNav", resp.content)
        self.assertIn(b"Sales &amp; Billing", resp.content)
        self.assertIn(b"GST &amp; Business Reports", resp.content)
        self.assertIn(b"erp-trial-balance", resp.content)

    def test_seed_86_master_templates_is_idempotent(self):
        from content_studio.erp_master_seed import seed_erp_master_templates
        from content_studio.models import DesignTemplate

        res1 = seed_erp_master_templates()
        self.assertEqual(res1["created"], 86)
        self.assertEqual(res1["total"], 86)

        res2 = seed_erp_master_templates()
        self.assertEqual(res2["created"], 0)
        self.assertEqual(res2["existing"], 86)
        self.assertEqual(DesignTemplate.objects.filter(category__startswith="erp-").count(), 86)

    def test_use_template_creates_independent_user_owned_project_and_isolates_tenants(self):
        from content_studio.erp_master_seed import seed_erp_master_templates
        from content_studio.models import DesignProject, DesignTemplate

        seed_erp_master_templates()
        master = DesignTemplate.objects.filter(category="erp-invoice", subcategory="classic").first()
        self.assertIsNotNone(master)
        orig_config = dict(master.config)

        other = User.objects.create_user(username="j3_other", email="j3_other@example.com", password="pw")

        self.client.force_login(self.user)
        resp1 = self.client.post(reverse("content_studio:template_use", args=[master.id]))
        self.assertEqual(resp1.status_code, 302)
        p1 = DesignProject.objects.filter(owner=self.user).order_by("-id").first()
        self.assertIsNotNone(p1)
        self.assertGreaterEqual(p1.elements.count(), 1)

        # Master template config remains unchanged
        master.refresh_from_db()
        self.assertEqual(master.config, orig_config)

        # Other user cannot open User A's project
        self.client.force_login(other)
        deny_resp = self.client.get(reverse("content_studio:design_edit", args=[p1.id]))
        self.assertIn(deny_resp.status_code, (302, 403, 404))
