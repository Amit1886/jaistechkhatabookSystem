from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase
from django.urls import reverse

from billing.models import Plan, FeatureRegistry, PlanFeature, Subscription
from digital_card.models import (
    CardAddon,
    CardBlock,
    CardTemplate,
    DigitalCard,
    NFCCard,
    PhysicalCardOrder,
    UniversalProfile,
    UserAddonEntitlement,
)
from digital_card.services import (
    create_default_digital_card,
    ensure_system_card_templates,
    regenerate_card_qr_token,
)
from digital_card.entitlements import (
    ensure_subscription_plans_and_features,
    FeatureEntitlementService,
    FEATURE_DIGITAL_CARD,
    FEATURE_NFC_MANAGEMENT,
    FEATURE_PHYSICAL_CARD_ORDER,
    FEATURE_QR_REGENERATION,
    FEATURE_PRODUCTS_SHOWCASE,
)

User = get_user_model()


class DigitalCardPhase2Tests(TestCase):
    def setUp(self):
        from django.db.models.signals import post_save
        from django.contrib.auth.signals import user_logged_in

        try:
            from billing.signals import ensure_plan_features_on_plan_save
            post_save.disconnect(ensure_plan_features_on_plan_save, sender=Plan)
        except Exception:
            pass

        try:
            from khataapp.core_engine.signals.handlers import engine_on_user_login
            user_logged_in.disconnect(engine_on_user_login)
        except Exception:
            pass

        ensure_system_card_templates()
        ensure_subscription_plans_and_features()

        self.user = User.objects.create_user(
            username="phase2user",
            email="phase2@example.com",
            password="securePassword123!",
        )
        self.other_user = User.objects.create_user(
            username="otheruser",
            email="other@example.com",
            password="securePassword123!",
        )

        self.profile = UniversalProfile.objects.create(
            owner=self.user,
            display_name="Phase 2 Professional",
            headline="Solutions Architect",
            phone="+919876543210",
            email="phase2@example.com",
        )
        self.card = create_default_digital_card(self.profile, template_slug="modern")
        self.client = Client()

    def test_01_all_8_built_in_templates_exist(self):
        slugs = [
            "modern", "professional", "business", "minimal",
            "premium", "personal", "shop", "service_business"
        ]
        for slug in slugs:
            t = CardTemplate.objects.filter(slug=slug).first()
            self.assertIsNotNone(t, f"Template '{slug}' should exist.")
            self.assertTrue(bool(t.primary_color))
            self.assertTrue(bool(t.font_family))

    def test_02_nfc_active_card_redirects(self):
        nfc = NFCCard.objects.create(
            card_uid="NFC-TEST-ACTIVE-01",
            digital_card=self.card,
            status=NFCCard.Status.ACTIVE,
        )
        url = reverse("nfc_tap_redirect", kwargs={"card_uid": nfc.card_uid})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, self.card.get_public_url())

        nfc.refresh_from_db()
        self.assertEqual(nfc.tap_count, 1)
        self.assertIsNotNone(nfc.last_tapped_at)

    def test_03_nfc_inactive_card_blocks(self):
        nfc = NFCCard.objects.create(
            card_uid="NFC-TEST-INACTIVE-01",
            digital_card=self.card,
            status=NFCCard.Status.INACTIVE,
        )
        url = reverse("nfc_tap_redirect", kwargs={"card_uid": nfc.card_uid})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "Card Inactive", status_code=403)

    def test_04_nfc_lost_card_blocks(self):
        nfc = NFCCard.objects.create(
            card_uid="NFC-TEST-LOST-01",
            digital_card=self.card,
            status=NFCCard.Status.LOST,
        )
        url = reverse("nfc_tap_redirect", kwargs={"card_uid": nfc.card_uid})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "Card Reported Lost", status_code=403)

    def test_05_nfc_replaced_card_handling(self):
        old_nfc = NFCCard.objects.create(
            card_uid="NFC-TEST-OLD-01",
            digital_card=self.card,
            status=NFCCard.Status.ACTIVE,
        )
        new_nfc = NFCCard.objects.create(
            card_uid="NFC-TEST-NEW-02",
            digital_card=self.card,
            status=NFCCard.Status.PENDING,
        )
        old_nfc.replace_with(new_nfc)

        old_nfc.refresh_from_db()
        new_nfc.refresh_from_db()

        self.assertEqual(old_nfc.status, NFCCard.Status.REPLACED)
        self.assertEqual(new_nfc.status, NFCCard.Status.ACTIVE)

        # Old card tap is blocked
        resp = self.client.get(reverse("nfc_tap_redirect", kwargs={"card_uid": old_nfc.card_uid}))
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "Card Replaced", status_code=403)

        # New card tap redirects
        resp_new = self.client.get(reverse("nfc_tap_redirect", kwargs={"card_uid": new_nfc.card_uid}))
        self.assertEqual(resp_new.status_code, 302)

    def test_06_invalid_nfc_returns_404(self):
        resp = self.client.get(reverse("nfc_tap_redirect", kwargs={"card_uid": "NON-EXISTENT-UID"}))
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Card Unrecognized", status_code=404)

    def test_07_qr_regeneration_rotates_slug(self):
        old_slug = self.card.slug
        old_token = self.card.security_token

        new_slug, new_token = regenerate_card_qr_token(self.card, requested_by=self.user)

        self.assertNotEqual(old_slug, new_slug)
        self.assertNotEqual(old_token, new_token)

        self.card.refresh_from_db()
        self.assertEqual(self.card.slug, new_slug)
        self.assertEqual(self.card.security_token, new_token)

    def test_08_printable_badge_view_success(self):
        url = reverse("public_card:card_print", kwargs={"slug": self.card.slug})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Print Visiting Card")
        self.assertContains(resp, self.profile.display_name)
        self.assertContains(resp, "data:image/png;base64,")

    def test_09_physical_card_order_creation(self):
        self.client.force_login(self.user)

        # Grant physical card feature via Silver/Gold plan or override
        silver_plan = Plan.objects.get(slug="silver")
        Subscription.objects.create(user=self.user, plan=silver_plan, status="active")

        # Give physical card order entitlement
        feat_phys = FeatureRegistry.objects.get(key=FEATURE_PHYSICAL_CARD_ORDER)
        PlanFeature.objects.update_or_create(plan=silver_plan, feature=feat_phys, defaults={"enabled": True})

        url = reverse("digital_card:order_physical_card", kwargs={"pk": self.card.id})
        order_data = {
            "card_material": PhysicalCardOrder.Material.METAL_OBSIDIAN,
            "custom_name_on_card": "Vikram Sharma VIP",
            "custom_headline": "Managing Director",
            "shipping_name": "Vikram Sharma",
            "shipping_phone": "+919876543210",
            "shipping_address": "Suite 404, Tech Park, Connaught Place",
            "shipping_city": "New Delhi",
            "shipping_state": "Delhi",
            "shipping_pincode": "110001",
        }
        resp = self.client.post(url, order_data)
        self.assertEqual(resp.status_code, 302)

        order = PhysicalCardOrder.objects.filter(user=self.user).first()
        self.assertIsNotNone(order)
        self.assertEqual(order.card_material, PhysicalCardOrder.Material.METAL_OBSIDIAN)
        self.assertEqual(order.custom_name_on_card, "Vikram Sharma VIP")
        self.assertEqual(order.amount, Decimal("2499.00"))
        self.assertIsNotNone(order.nfc_card)
        self.assertEqual(order.nfc_card.status, NFCCard.Status.PENDING)

    def test_10_subscription_plans_and_features_registered(self):
        expected_plans = ["free", "basic", "premium", "silver", "gold", "diamond"]
        for p_slug in expected_plans:
            self.assertTrue(Plan.objects.filter(slug=p_slug).exists(), f"Plan {p_slug} should exist.")

        self.assertTrue(FeatureRegistry.objects.filter(key=FEATURE_DIGITAL_CARD).exists())
        self.assertTrue(FeatureRegistry.objects.filter(key=FEATURE_NFC_MANAGEMENT).exists())
        self.assertTrue(FeatureRegistry.objects.filter(key=FEATURE_PHYSICAL_CARD_ORDER).exists())

    def test_11_feature_entitlement_free_plan_restrictions(self):
        # A free user without subscription should not have NFC or Physical Card access
        has_nfc = FeatureEntitlementService.has_feature(self.user, FEATURE_NFC_MANAGEMENT)
        self.assertFalse(has_nfc)

        has_phys = FeatureEntitlementService.has_feature(self.user, FEATURE_PHYSICAL_CARD_ORDER)
        self.assertFalse(has_phys)

        # But free user should have digital card & basic QR
        has_card = FeatureEntitlementService.has_feature(self.user, FEATURE_DIGITAL_CARD)
        self.assertTrue(has_card)

    def test_12_feature_entitlement_silver_gold_plan_grants_access(self):
        silver_plan = Plan.objects.get(slug="silver")
        sub = Subscription.objects.create(user=self.user, plan=silver_plan, status="active")

        # Silver plan includes NFC management
        has_nfc = FeatureEntitlementService.has_feature(self.user, FEATURE_NFC_MANAGEMENT)
        self.assertTrue(has_nfc)

    def test_13_user_addon_entitlement_overrides_plan(self):
        # User is on free plan
        self.assertFalse(FeatureEntitlementService.has_feature(self.user, FEATURE_NFC_MANAGEMENT))

        # Admin / user buys the NFC add-on
        addon = CardAddon.objects.create(
            key=FEATURE_NFC_MANAGEMENT,
            name="NFC Tap & Hardware Add-on",
            price=Decimal("499.00"),
        )
        UserAddonEntitlement.objects.create(user=self.user, addon=addon, is_active=True)

        # Now user has NFC feature access!
        self.assertTrue(FeatureEntitlementService.has_feature(self.user, FEATURE_NFC_MANAGEMENT))

    def test_14_block_config_sanitization(self):
        self.client.force_login(self.user)

        # Give product showcase feature
        silver_plan = Plan.objects.get(slug="silver")
        Subscription.objects.create(user=self.user, plan=silver_plan, status="active")
        feat_prod = FeatureRegistry.objects.get(key=FEATURE_PRODUCTS_SHOWCASE)
        PlanFeature.objects.update_or_create(plan=silver_plan, feature=feat_prod, defaults={"enabled": True})

        prod_block = self.card.blocks.filter(block_type=CardBlock.BlockType.PRODUCTS).first()
        self.assertIsNotNone(prod_block)

        url = reverse("digital_card:block_config", kwargs={"pk": self.card.id, "block_id": prod_block.id})
        malicious_payload = {
            "config": {
                "headline": "<script>alert('xss')</script>Featured Deals",
                "custom_note": "Harmless note",
            }
        }
        resp = self.client.post(url, malicious_payload, content_type="application/json")
        self.assertEqual(resp.status_code, 200)

        prod_block.refresh_from_db()
        self.assertNotIn("<script>", prod_block.config.get("headline", ""))
        self.assertEqual(prod_block.config.get("headline"), "alert('xss')Featured Deals")
