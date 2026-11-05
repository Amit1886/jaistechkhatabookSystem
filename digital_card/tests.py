from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse

from .models import UniversalProfile, DigitalCard, CardTemplate, CardBlock, CardAnalytics
from .registry import registry
from .services import (
    UniversalProfileSyncService,
    create_default_digital_card,
    generate_vcard_content,
    ensure_system_card_templates,
)

User = get_user_model()


class UniversalProfileAndDigitalCardTests(TestCase):
    def setUp(self):
        ensure_system_card_templates()
        self.client = Client()

        # Disconnect login daily task handler in test mode if present
        try:
            from django.contrib.auth.signals import user_logged_in
            from khataapp.core_engine.signals.handlers import engine_on_user_login
            user_logged_in.disconnect(engine_on_user_login)
        except Exception:
            pass

        self.user_a = User.objects.create_user(
            username="testuser_a",
            email="usera@example.com",
            password="password12345",
            first_name="Vikram",
            last_name="Sharma",
            mobile="9876543210",
        )
        self.user_b = User.objects.create_user(
            username="testuser_b",
            email="userb@example.com",
            password="password12345",
            first_name="Rahul",
            last_name="Verma",
            mobile="9876543211",
        )

    def test_01_profile_creation(self):
        """Test creating a direct UniversalProfile."""
        profile = UniversalProfile.objects.create(
            owner=self.user_a,
            profile_type=UniversalProfile.ProfileType.PERSONAL,
            display_name="Vikram Sharma",
            headline="Principal Enterprise Architect",
            phone="9876543210",
            email="usera@example.com",
            city="Bengaluru",
            state="Karnataka",
        )
        self.assertEqual(profile.display_name, "Vikram Sharma")
        self.assertEqual(profile.profile_type, "personal")
        self.assertTrue(profile.is_active)
        self.assertEqual(profile.visibility, "public")

    def test_02_sync_from_user(self):
        """Test syncing a UniversalProfile from existing User model."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        self.assertEqual(profile.display_name, "Vikram Sharma")
        self.assertEqual(profile.email, "usera@example.com")
        self.assertEqual(profile.phone, "9876543210")
        self.assertEqual(profile.owner, self.user_a)

    def test_03_sync_from_party_customer_and_supplier(self):
        """Test syncing a UniversalProfile from khataapp.Party."""
        from khataapp.models import Party
        customer_party = Party(
            id=991,
            owner=self.user_a,
            name="Apex Retail Pvt Ltd",
            mobile="9112233445",
            email="apex@retail.in",
            party_type="customer",
            address="Brigade Road, Bengaluru",
            gst="29ABCDE1234F1Z5",
            upi_id="apex@upi",
        )
        profile = UniversalProfileSyncService.sync_from_party(customer_party)
        self.assertEqual(profile.display_name, "Apex Retail Pvt Ltd")
        self.assertEqual(profile.profile_type, UniversalProfile.ProfileType.CUSTOMER)
        self.assertEqual(profile.phone, "9112233445")
        self.assertEqual(profile.metadata.get("upi_id"), "apex@upi")

    def test_04_sync_from_vendor(self):
        """Test syncing from vendors.Vendor model."""
        from vendors.models import Vendor
        vendor = Vendor(
            id=992,
            owner=self.user_a,
            name="Mega Mart Hub",
            subdomain="megamart",
        )
        profile = UniversalProfileSyncService.sync_from_vendor(vendor)
        self.assertEqual(profile.display_name, "Mega Mart Hub")
        self.assertEqual(profile.profile_type, UniversalProfile.ProfileType.VENDOR)
        self.assertEqual(profile.metadata.get("subdomain"), "megamart")

    def test_05_sync_from_employee_profile(self):
        """Test syncing from apps.platform.workforce.models.EmployeeProfile."""
        from apps.platform.workforce.models import EmployeeProfile

        emp = EmployeeProfile(
            id=993,
            user=self.user_a,
            employee_code="EMP-1001",
            worker_type=EmployeeProfile.WorkerType.EMPLOYEE,
        )
        profile = UniversalProfileSyncService.sync_from_employee(emp)
        self.assertEqual(profile.display_name, "Vikram Sharma")
        self.assertEqual(profile.profile_type, UniversalProfile.ProfileType.EMPLOYEE)
        self.assertEqual(profile.metadata.get("employee_code"), "EMP-1001")

    def test_06_sync_from_field_agent(self):
        """Test syncing from khataapp.models.FieldAgent."""
        from khataapp.models import FieldAgent
        agent = FieldAgent(
            id=994,
            owner=self.user_a,
            user=self.user_b,
            role="collector",
            mobile="9876543211",
        )
        profile = UniversalProfileSyncService.sync_from_field_agent(agent)
        self.assertEqual(profile.display_name, "Rahul Verma")
        self.assertEqual(profile.profile_type, UniversalProfile.ProfileType.SALES_AGENT)
        self.assertEqual(profile.phone, "9876543211")

    def test_07_sync_from_lead(self):
        """Test syncing from leads.models.Lead."""
        from leads.models import Lead
        lead = Lead(
            id=995,
            created_by=self.user_a,
            name="Rajesh Khanna",
            mobile="9988776655",
            email="rajesh@leads.in",
            source="whatsapp",
            status="hot",
        )
        profile = UniversalProfileSyncService.sync_from_lead(lead)
        self.assertEqual(profile.display_name, "Rajesh Khanna")
        self.assertEqual(profile.profile_type, UniversalProfile.ProfileType.LEAD)
        self.assertEqual(profile.phone, "9988776655")

    def test_08_card_creation_and_blocks_initialization(self):
        """Verify DigitalCard auto-creates all 17 default blocks."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        card = create_default_digital_card(profile, template_slug="glassmorphic")

        self.assertIsNotNone(card.slug)
        self.assertTrue(card.is_active)
        self.assertEqual(card.visibility, "public")
        self.assertEqual(card.blocks.count(), len(registry.all()))
        self.assertTrue(card.blocks.filter(block_type="profile_header").exists())
        self.assertTrue(card.blocks.filter(block_type="whatsapp").exists())
        self.assertTrue(card.blocks.filter(block_type="payment").exists())

    def test_09_public_card_access_unauthenticated(self):
        """Verify anyone can access public visiting card via /card/<slug>/ without login."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        card = create_default_digital_card(profile)

        url = reverse("public_card:card_detail", kwargs={"slug": card.slug})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Vikram Sharma")
        self.assertContains(resp, "Save to Contacts")

        # Verify views count incremented
        card.refresh_from_db()
        self.assertEqual(card.views_count, 1)

    def test_10_private_data_protection(self):
        """Verify customer ledger, password hashes, and invoice details are NEVER exposed."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        card = create_default_digital_card(profile)

        url = reverse("public_card:card_detail", kwargs={"slug": card.slug})
        resp = self.client.get(url)

        # The hashed password of user_a must NEVER appear
        self.assertNotContains(resp, self.user_a.password)
        # Internal balance / invoice keywords must not leak
        self.assertNotContains(resp, "balance_due")
        self.assertNotContains(resp, "secret_key")

    def test_11_inactive_card_returns_404(self):
        """Verify inactive card returns 404 splash page."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        card = create_default_digital_card(profile)
        card.is_active = False
        card.save()

        url = reverse("public_card:card_detail", kwargs={"slug": card.slug})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Digital Card Unavailable", status_code=404)

    def test_12_invalid_slug_returns_404(self):
        """Verify non-existent slug returns 404 cleanly."""
        url = reverse("public_card:card_detail", kwargs={"slug": "non-existent-random-slug-12345"})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 404)

    def test_13_vcard_download(self):
        """Verify vCard download returns RFC 6350 .vcf format."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        card = create_default_digital_card(profile)

        url = reverse("public_card:card_vcard", kwargs={"slug": card.slug})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/vcard", resp["Content-Type"])
        self.assertIn("BEGIN:VCARD", resp.content.decode("utf-8"))
        self.assertIn("FN:Vikram Sharma", resp.content.decode("utf-8"))
        self.assertIn("TEL;TYPE=CELL,VOICE:9876543210", resp.content.decode("utf-8"))
        self.assertIn("END:VCARD", resp.content.decode("utf-8"))

    def test_14_card_customization_and_block_toggle(self):
        """Verify block toggle and customization permissions."""
        profile = UniversalProfileSyncService.sync_from_user(self.user_a)
        card = create_default_digital_card(profile)
        block = card.blocks.filter(block_type="about").first()

        # User B cannot toggle User A's block
        self.client.force_login(self.user_b)
        toggle_url = reverse("digital_card:block_toggle", kwargs={"pk": card.id, "block_id": block.id})
        resp = self.client.post(toggle_url)
        self.assertEqual(resp.status_code, 403)

        # User A can toggle their own block
        self.client.force_login(self.user_a)
        resp = self.client.post(toggle_url)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["is_visible"])
        block.refresh_from_db()
        self.assertFalse(block.is_visible)
