import logging
from decimal import Decimal
from django.core.exceptions import PermissionDenied
from django.db import models

logger = logging.getLogger(__name__)

# Feature Keys Constants
FEATURE_DIGITAL_CARD = "digital_card"
FEATURE_CUSTOM_TEMPLATES = "custom_templates"
FEATURE_CUSTOM_BRANDING = "custom_branding"
FEATURE_QR_SYSTEM = "qr_system"
FEATURE_QR_REGENERATION = "qr_regeneration"
FEATURE_NFC_MANAGEMENT = "nfc_management"
FEATURE_PRODUCTS_SHOWCASE = "products_showcase"
FEATURE_SERVICES_SHOWCASE = "services_showcase"
FEATURE_UPI_PAYMENTS = "upi_payments"
FEATURE_CARD_ANALYTICS = "card_analytics"
FEATURE_OFFERS_EVENTS = "offers_events"
FEATURE_PHYSICAL_CARD_ORDER = "physical_card_order"

FEATURE_DEFINITIONS = [
    {
        "key": FEATURE_DIGITAL_CARD,
        "label": "Universal Digital Business Card",
        "group": "Digital Identity",
        "description": "Create and publish a mobile-first digital visiting card.",
        "sort_order": 10,
    },
    {
        "key": FEATURE_CUSTOM_TEMPLATES,
        "label": "All 8 Designer Card Templates",
        "group": "Digital Identity",
        "description": "Unlock modern, professional, business, minimal, premium, personal, shop, service templates.",
        "sort_order": 20,
    },
    {
        "key": FEATURE_CUSTOM_BRANDING,
        "label": "Custom Colors & Typography",
        "group": "Digital Identity",
        "description": "Customize hex colors, fonts, cover image, and logo branding.",
        "sort_order": 30,
    },
    {
        "key": FEATURE_QR_SYSTEM,
        "label": "Dynamic Profile QR System",
        "group": "Sharing & Connectivity",
        "description": "Download SVG/PNG dynamic QR and printable business cards.",
        "sort_order": 40,
    },
    {
        "key": FEATURE_QR_REGENERATION,
        "label": "Security QR Token Regeneration",
        "group": "Sharing & Connectivity",
        "description": "Rotate card security tokens to invalidate leaked or outdated QR prints.",
        "sort_order": 50,
    },
    {
        "key": FEATURE_NFC_MANAGEMENT,
        "label": "NFC Hardware Tap & Sync",
        "group": "Sharing & Connectivity",
        "description": "Link, activate, replace, and manage contactless NFC cards.",
        "sort_order": 60,
    },
    {
        "key": FEATURE_PRODUCTS_SHOWCASE,
        "label": "Product Catalog Showcase",
        "group": "Commerce & Showcase",
        "description": "Feature store products directly on your digital card.",
        "sort_order": 70,
    },
    {
        "key": FEATURE_SERVICES_SHOWCASE,
        "label": "Services & Booking Catalog",
        "group": "Commerce & Showcase",
        "description": "Display offered services, pricing, and booking links.",
        "sort_order": 80,
    },
    {
        "key": FEATURE_UPI_PAYMENTS,
        "label": "Instant UPI / Direct Payment Button",
        "group": "Commerce & Showcase",
        "description": "Collect instant customer payments via custom UPI ID or QR.",
        "sort_order": 90,
    },
    {
        "key": FEATURE_CARD_ANALYTICS,
        "label": "Card Views & Click Analytics",
        "group": "Analytics & Intelligence",
        "description": "Detailed breakdown of views, shares, vCard downloads, and links tapped.",
        "sort_order": 100,
    },
    {
        "key": FEATURE_OFFERS_EVENTS,
        "label": "Offers & Live Event Announcements",
        "group": "Marketing",
        "description": "Promote flash deals, festive offers, and upcoming webinars.",
        "sort_order": 110,
    },
    {
        "key": FEATURE_PHYSICAL_CARD_ORDER,
        "label": "Order Custom Physical NFC Cards",
        "group": "Hardware",
        "description": "Order engraved Metal, Wood, Acrylic or Matte PVC physical cards.",
        "sort_order": 120,
    },
]

FEATURE_LABELS = {fdef["key"]: fdef["label"] for fdef in FEATURE_DEFINITIONS}
FEATURE_DESCRIPTIONS = {fdef["key"]: fdef["description"] for fdef in FEATURE_DEFINITIONS}


def get_plans_including_feature(feature_key):
    """Return list of plan names that include the given feature key."""
    return [p["name"] for p in PLAN_DEFINITIONS if feature_key in p["features"]]


PLAN_DEFINITIONS = [
    {
        "name": "Free Plan",
        "slug": "free",
        "price_monthly": Decimal("0.00"),
        "price_yearly": Decimal("0.00"),
        "trial_days": 0,
        "description": "Starter plan with basic digital visiting card and standard QR code.",
        "features": [
            FEATURE_DIGITAL_CARD,
            FEATURE_QR_SYSTEM,
        ],
    },
    {
        "name": "Basic Plan",
        "slug": "basic",
        "price_monthly": Decimal("199.00"),
        "price_yearly": Decimal("1999.00"),
        "trial_days": 7,
        "description": "For professionals needing custom branding, vCard, and UPI payments.",
        "features": [
            FEATURE_DIGITAL_CARD,
            FEATURE_QR_SYSTEM,
            FEATURE_CUSTOM_BRANDING,
            FEATURE_UPI_PAYMENTS,
            FEATURE_CARD_ANALYTICS,
        ],
    },
    {
        "name": "Premium Plan",
        "slug": "premium",
        "price_monthly": Decimal("499.00"),
        "price_yearly": Decimal("4999.00"),
        "trial_days": 7,
        "description": "For growing businesses featuring all 8 templates, products, and services.",
        "features": [
            FEATURE_DIGITAL_CARD,
            FEATURE_QR_SYSTEM,
            FEATURE_CUSTOM_BRANDING,
            FEATURE_CUSTOM_TEMPLATES,
            FEATURE_PRODUCTS_SHOWCASE,
            FEATURE_SERVICES_SHOWCASE,
            FEATURE_UPI_PAYMENTS,
            FEATURE_CARD_ANALYTICS,
            FEATURE_OFFERS_EVENTS,
            FEATURE_QR_REGENERATION,
        ],
    },
    {
        "name": "Silver Plan",
        "slug": "silver",
        "price_monthly": Decimal("799.00"),
        "price_yearly": Decimal("7999.00"),
        "trial_days": 14,
        "description": "Includes NFC hardware card integration, tap-to-share, and token security.",
        "features": [
            FEATURE_DIGITAL_CARD,
            FEATURE_QR_SYSTEM,
            FEATURE_CUSTOM_BRANDING,
            FEATURE_CUSTOM_TEMPLATES,
            FEATURE_PRODUCTS_SHOWCASE,
            FEATURE_SERVICES_SHOWCASE,
            FEATURE_UPI_PAYMENTS,
            FEATURE_CARD_ANALYTICS,
            FEATURE_OFFERS_EVENTS,
            FEATURE_QR_REGENERATION,
            FEATURE_NFC_MANAGEMENT,
        ],
    },
    {
        "name": "Gold Plan",
        "slug": "gold",
        "price_monthly": Decimal("1499.00"),
        "price_yearly": Decimal("14999.00"),
        "trial_days": 14,
        "description": "Physical card manufacturing, multi-card management, and dedicated support.",
        "features": [
            FEATURE_DIGITAL_CARD,
            FEATURE_QR_SYSTEM,
            FEATURE_CUSTOM_BRANDING,
            FEATURE_CUSTOM_TEMPLATES,
            FEATURE_PRODUCTS_SHOWCASE,
            FEATURE_SERVICES_SHOWCASE,
            FEATURE_UPI_PAYMENTS,
            FEATURE_CARD_ANALYTICS,
            FEATURE_OFFERS_EVENTS,
            FEATURE_QR_REGENERATION,
            FEATURE_NFC_MANAGEMENT,
            FEATURE_PHYSICAL_CARD_ORDER,
        ],
    },
    {
        "name": "Diamond Plan",
        "slug": "diamond",
        "price_monthly": Decimal("2999.00"),
        "price_yearly": Decimal("29999.00"),
        "trial_days": 30,
        "description": "Enterprise complete package: priority production, metal/wood cards, unlimited taps.",
        "features": [
            FEATURE_DIGITAL_CARD,
            FEATURE_QR_SYSTEM,
            FEATURE_CUSTOM_BRANDING,
            FEATURE_CUSTOM_TEMPLATES,
            FEATURE_PRODUCTS_SHOWCASE,
            FEATURE_SERVICES_SHOWCASE,
            FEATURE_UPI_PAYMENTS,
            FEATURE_CARD_ANALYTICS,
            FEATURE_OFFERS_EVENTS,
            FEATURE_QR_REGENERATION,
            FEATURE_NFC_MANAGEMENT,
            FEATURE_PHYSICAL_CARD_ORDER,
        ],
    },
]


def ensure_subscription_plans_and_features():
    """Seed / synchronize all 6 SaaS plans and feature mappings in the existing billing system."""
    from billing.models import Plan, FeatureRegistry, PlanFeature

    # 1. Register Features
    created_features = {}
    for f_data in FEATURE_DEFINITIONS:
        feat, _ = FeatureRegistry.objects.update_or_create(
            key=f_data["key"],
            defaults={
                "label": f_data["label"],
                "group": f_data["group"],
                "description": f_data["description"],
                "sort_order": f_data["sort_order"],
                "active": True,
            },
        )
        created_features[f_data["key"]] = feat

    # 2. Register Plans and Map Features
    for p_data in PLAN_DEFINITIONS:
        plan, _ = Plan.objects.update_or_create(
            slug=p_data["slug"],
            defaults={
                "name": p_data["name"],
                "price": p_data["price_monthly"],
                "price_monthly": p_data["price_monthly"],
                "price_yearly": p_data["price_yearly"],
                "trial_days": p_data["trial_days"],
                "description": p_data["description"],
                "active": True,
            },
        )
        # Map Plan Features
        allowed_keys = set(p_data["features"])
        for key, feat in created_features.items():
            PlanFeature.objects.update_or_create(
                plan=plan,
                feature=feat,
                defaults={"enabled": (key in allowed_keys)},
            )


class FeatureEntitlementService:
    """
    Backend-driven feature access control:
    Evaluates user plan, active subscription, user feature overrides, add-on entitlements, and superuser status.
    """

    @classmethod
    def has_feature(cls, user, feature_key: str) -> bool:
        if not user or not user.is_authenticated:
            return False

        # Superusers and staff have full access
        if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
            return True

        from billing.models import FeatureRegistry, UserFeatureOverride, Subscription, PlanFeature
        from .models import UserAddonEntitlement

        # 1. Check explicit user override
        override = UserFeatureOverride.objects.filter(user=user, feature__key=feature_key).first()
        if override:
            return override.is_enabled

        # 2. Check purchased add-on entitlements
        addon_entitlement = UserAddonEntitlement.objects.filter(
            user=user,
            addon__key=feature_key,
            is_active=True,
        ).first()
        if addon_entitlement:
            return True

        # 3. Check active subscription plan
        sub = Subscription.objects.filter(user=user, status="active").select_related("plan").first()
        if sub and sub.plan:
            plan_feature = PlanFeature.objects.filter(
                plan=sub.plan,
                feature__key=feature_key,
                enabled=True,
            ).first()
            if plan_feature:
                return True

        # 4. Fallback to default Free plan
        from billing.models import Plan
        free_plan = Plan.objects.filter(models.Q(slug="free") | models.Q(price_monthly=Decimal("0.00"))).first()
        if free_plan:
            free_feat = PlanFeature.objects.filter(
                plan=free_plan,
                feature__key=feature_key,
                enabled=True,
            ).first()
            if free_feat:
                return True

        # Platform base default features always granted even without active subscription
        if feature_key in (FEATURE_DIGITAL_CARD, FEATURE_QR_SYSTEM):
            return True

        return False

    @classmethod
    def require_feature(cls, user, feature_key: str, error_message: str = None):
        """Raise PermissionDenied if user is not entitled to this feature."""
        if not cls.has_feature(user, feature_key):
            msg = error_message or f"Your current subscription plan does not include the '{feature_key}' feature. Please upgrade your plan."
            raise PermissionDenied(msg)

    @classmethod
    def check_feature_or_upgrade(cls, user, feature_key: str, request=None):
        """
        Return None when the user is entitled to *feature_key*.

        Otherwise return an HttpResponse that renders the upgrade-required
        page with a 403 status – suitable for returning directly from a
        view.  When *request* is omitted the call falls back to
        require_feature() behaviour (PermissionDenied).
        """
        if cls.has_feature(user, feature_key):
            return None

        if request is not None:
            from django.shortcuts import render
            label = FEATURE_LABELS.get(feature_key, feature_key)
            description = FEATURE_DESCRIPTIONS.get(feature_key, "")
            plans = get_plans_including_feature(feature_key)
            return render(request, "core/upgrade_required.html", {
                "feature_label": label,
                "feature_description": description,
                "upgrade_plans": plans,
            }, status=403)

        cls.require_feature(user, feature_key)
