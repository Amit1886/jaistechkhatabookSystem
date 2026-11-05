import hashlib
import secrets
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.text import slugify


class UniversalProfile(models.Model):
    class ProfileType(models.TextChoices):
        PERSONAL = "personal", "Personal Profile"
        BUSINESS = "business", "Business Profile"
        CUSTOMER = "customer", "Customer"
        VENDOR = "vendor", "Vendor / Supplier"
        EMPLOYEE = "employee", "Employee / Staff"
        SALES_AGENT = "sales_agent", "Sales Agent"
        ECOMMERCE_CUSTOMER = "ecommerce_customer", "E-commerce Customer"
        SELF_CHECKOUT_GUEST = "self_checkout_guest", "Self Checkout Guest"
        LEAD = "lead", "Lead"
        OTHER = "other", "Other"

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        UNLISTED = "unlisted", "Unlisted (Link Only)"
        PRIVATE = "private", "Private"

    profile_type = models.CharField(
        max_length=40,
        choices=ProfileType.choices,
        default=ProfileType.PERSONAL,
        db_index=True,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="universal_profiles",
        help_text="Primary ERP user who owns or manages this profile.",
    )
    tenant = models.ForeignKey(
        "platform_identity.Tenant",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="universal_profiles",
    )

    # Polymorphic pointer to underlying ERP entity
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    content_object = GenericForeignKey("content_type", "object_id")

    # Core Identity Details
    display_name = models.CharField(max_length=200, db_index=True)
    headline = models.CharField(max_length=255, blank=True, default="")
    bio = models.TextField(blank=True, default="")

    # Media & Visuals
    avatar = models.ImageField(upload_to="digital_card/avatars/", null=True, blank=True)
    avatar_url = models.URLField(blank=True, default="")
    cover_image = models.ImageField(upload_to="digital_card/covers/", null=True, blank=True)
    cover_url = models.URLField(blank=True, default="")
    logo = models.ImageField(upload_to="digital_card/logos/", null=True, blank=True)
    logo_url = models.URLField(blank=True, default="")

    # Public Contact Channels
    phone = models.CharField(max_length=30, blank=True, default="")
    whatsapp = models.CharField(max_length=30, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    website = models.URLField(blank=True, default="")

    # Geographic Location
    address = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="India")
    pincode = models.CharField(max_length=20, blank=True, default="")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    # Rich Links & Media
    social_links = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    # Access & State
    is_active = models.BooleanField(default=True, db_index=True)
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at", "display_name")
        indexes = [
            models.Index(fields=["profile_type", "is_active", "visibility"]),
            models.Index(fields=["owner", "profile_type"]),
        ]

    def __str__(self):
        return f"{self.display_name} ({self.get_profile_type_display()})"

    def get_avatar(self):
        if self.avatar and hasattr(self.avatar, "url"):
            return self.avatar.url
        return self.avatar_url or ""

    def get_cover(self):
        if self.cover_image and hasattr(self.cover_image, "url"):
            return self.cover_image.url
        return self.cover_url or ""

    def get_logo(self):
        if self.logo and hasattr(self.logo, "url"):
            return self.logo.url
        return self.logo_url or ""


class CardTemplate(models.Model):
    class ThemeMode(models.TextChoices):
        MODERN = "modern", "Modern Glassmorphic"
        PROFESSIONAL = "professional", "Professional Corporate"
        BUSINESS = "business", "Executive Business"
        MINIMAL = "minimal", "Clean Minimal"
        PREMIUM = "premium", "Luxe Premium"
        PERSONAL = "personal", "Personal Creative"
        SHOP = "shop", "Retail Shop"
        SERVICE_BUSINESS = "service_business", "Service Business"
        # Backward-compatible choices
        GLASSMORHIC = "glassmorphic", "Glassmorphic Premium"
        DARK_SLEEK = "dark_sleek", "Dark Sleek Studio"
        CLEAN_MINIMAL = "clean_minimal", "Clean Minimal (Legacy)"
        CORPORATE_NAVY = "corporate_navy", "Corporate Navy (Legacy)"
        VIBRANT_BRAND = "vibrant_brand", "Vibrant Brand (Legacy)"

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=80, unique=True)
    theme_mode = models.CharField(
        max_length=30,
        choices=ThemeMode.choices,
        default=ThemeMode.GLASSMORHIC,
    )
    primary_color = models.CharField(max_length=20, default="#6366f1")
    accent_color = models.CharField(max_length=20, default="#06b6d4")
    background_color = models.CharField(max_length=20, default="#0f172a")
    card_bg = models.CharField(max_length=30, default="rgba(30, 41, 59, 0.75)")
    font_family = models.CharField(max_length=80, default="Inter, sans-serif")
    is_system = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.get_theme_mode_display()})"


class DigitalCard(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        UNLISTED = "unlisted", "Unlisted (Link Only)"
        PRIVATE = "private", "Private"

    profile = models.OneToOneField(
        UniversalProfile,
        on_delete=models.CASCADE,
        related_name="digital_card",
    )
    slug = models.SlugField(max_length=64, unique=True, db_index=True)
    title = models.CharField(max_length=200)
    template = models.ForeignKey(
        CardTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cards",
    )
    custom_styles = models.JSONField(default=dict, blank=True)

    is_active = models.BooleanField(default=True, db_index=True)
    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
        db_index=True,
    )

    enable_vcard = models.BooleanField(default=True)
    enable_share = models.BooleanField(default=True)

    views_count = models.PositiveIntegerField(default=0)
    shares_count = models.PositiveIntegerField(default=0)
    security_token = models.CharField(max_length=64, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        indexes = [
            models.Index(fields=["slug", "is_active", "visibility"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.slug})"

    def save(self, *args, **kwargs):
        if not self.slug:
            # Generate a secure short token slug without sequential predictable IDs
            base = slugify(self.title or self.profile.display_name or "card")[:28]
            rand_suffix = secrets.token_hex(4)
            self.slug = f"{base}-{rand_suffix}" if base else f"card-{rand_suffix}"
        if not self.security_token:
            self.security_token = secrets.token_urlsafe(24)
        super().save(*args, **kwargs)

    def get_public_url(self):
        from django.urls import reverse
        return reverse("public_card:card_detail", kwargs={"slug": self.slug})


class CardBlock(models.Model):
    class BlockType(models.TextChoices):
        PROFILE_HEADER = "profile_header", "Profile Header"
        ABOUT = "about", "About / Bio"
        CONTACT = "contact", "Direct Contact (Call & SMS)"
        WHATSAPP = "whatsapp", "WhatsApp Direct"
        EMAIL = "email", "Email"
        WEBSITE = "website", "Website"
        SOCIAL_LINKS = "social_links", "Social Links"
        LOCATION = "location", "Map & Location"
        GALLERY = "gallery", "Photo Gallery"
        VIDEO = "video", "Featured Video"
        PRODUCTS = "products", "Featured Products"
        SERVICES = "services", "Offered Services"
        EVENTS = "events", "Upcoming Events"
        OFFERS = "offers", "Special Offers"
        QR = "qr", "Card QR Code"
        PAYMENT = "payment", "UPI / Bank Payment"
        FOOTER = "footer", "Footer & Branding"

    card = models.ForeignKey(
        DigitalCard,
        on_delete=models.CASCADE,
        related_name="blocks",
    )
    block_type = models.CharField(
        max_length=50,
        choices=BlockType.choices,
        db_index=True,
    )
    title = models.CharField(max_length=150, blank=True, default="")
    order = models.PositiveIntegerField(default=0)
    is_visible = models.BooleanField(default=True)
    config = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("order", "id")
        unique_together = ("card", "block_type")

    def __str__(self):
        return f"{self.card.title} - {self.get_block_type_display()} (order={self.order})"


class CardAnalytics(models.Model):
    class EventType(models.TextChoices):
        VIEW = "view", "Card View"
        VCARD_DOWNLOAD = "vcard_download", "vCard Downloaded"
        CALL = "click_call", "Call Clicked"
        WHATSAPP = "click_whatsapp", "WhatsApp Clicked"
        EMAIL = "click_email", "Email Clicked"
        WEBSITE = "click_website", "Website Clicked"
        SOCIAL = "click_social", "Social Link Clicked"
        LOCATION = "click_location", "Map / Directions Clicked"
        PRODUCT = "click_product", "Product Clicked"
        PAYMENT = "click_payment", "Payment / UPI Clicked"
        SHARE = "click_share", "Card Shared"

    card = models.ForeignKey(
        DigitalCard,
        on_delete=models.CASCADE,
        related_name="analytics",
    )
    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
        db_index=True,
    )
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["card", "event_type", "created_at"]),
        ]

    @classmethod
    def record_event(cls, card, event_type, request=None, metadata=None):
        ip_hash = ""
        user_agent = ""
        if request:
            ip = request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR") or ""
            ip = ip.split(",")[0].strip()
            if ip:
                ip_hash = hashlib.sha256(ip.encode("utf-8")).hexdigest()[:32]
            user_agent = request.META.get("HTTP_USER_AGENT", "")[:255]

        return cls.objects.create(
            card=card,
            event_type=event_type,
            ip_hash=ip_hash,
            user_agent=user_agent,
            metadata=metadata or {},
        )


# =========================================================
# STEP 4: NFC CARD IDENTITY ARCHITECTURE
# =========================================================
class NFCCard(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending Activation"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        SUSPENDED = "suspended", "Suspended"
        LOST = "lost", "Reported Lost"
        REPLACED = "replaced", "Replaced"

    card_uid = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text="Unique hardware serial / secure token encoded on NFC chip (e.g., NFC-A1B2-C3D4).",
    )
    digital_card = models.ForeignKey(
        DigitalCard,
        on_delete=models.CASCADE,
        related_name="nfc_cards",
    )
    label = models.CharField(max_length=100, blank=True, default="Primary NFC Card")
    activation_code = models.CharField(
        max_length=32,
        blank=True,
        default="",
        help_text="Security pin / code for user self-activation.",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    tap_count = models.PositiveIntegerField(default=0)
    last_tapped_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    replacement_card = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previous_cards",
    )
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "NFC Card"
        verbose_name_plural = "NFC Cards"

    def __str__(self):
        return f"{self.card_uid} ({self.get_status_display()}) -> {self.digital_card.title}"

    def activate(self):
        from django.utils import timezone
        self.status = self.Status.ACTIVE
        self.activated_at = timezone.now()
        self.deactivated_at = None
        self.save(update_fields=["status", "activated_at", "deactivated_at", "updated_at"])

    def deactivate(self):
        from django.utils import timezone
        self.status = self.Status.INACTIVE
        self.deactivated_at = timezone.now()
        self.save(update_fields=["status", "deactivated_at", "updated_at"])

    def report_lost(self, notes=""):
        from django.utils import timezone
        self.status = self.Status.LOST
        self.deactivated_at = timezone.now()
        if notes:
            self.notes = f"{self.notes}\n[LOST REPORTED]: {notes}".strip()
        self.save(update_fields=["status", "deactivated_at", "notes", "updated_at"])

    def replace_with(self, new_card):
        from django.utils import timezone
        self.status = self.Status.REPLACED
        self.replacement_card = new_card
        self.deactivated_at = timezone.now()
        self.save(update_fields=["status", "replacement_card", "deactivated_at", "updated_at"])
        new_card.activate()

    def record_tap(self):
        from django.utils import timezone
        self.tap_count = models.F("tap_count") + 1
        self.last_tapped_at = timezone.now()
        self.save(update_fields=["tap_count", "last_tapped_at"])


# =========================================================
# STEP 5: PHYSICAL CARD ORDER FOUNDATION
# =========================================================
class PhysicalCardOrder(models.Model):
    class Material(models.TextChoices):
        PVC_MATTE = "pvc_matte", "Premium Matte PVC"
        METAL_OBSIDIAN = "metal_obsidian", "Executive Metal Obsidian"
        BAMBOO_WOOD = "bamboo_wood", "Eco Bamboo Wood"
        FROSTED_ACRYLIC = "frosted_acrylic", "Luxe Frosted Acrylic"

    class OrderStatus(models.TextChoices):
        PLACED = "placed", "Order Placed"
        CONFIRMED = "confirmed", "Confirmed"
        MANUFACTURING = "manufacturing", "In Production / Manufacturing"
        QA = "qa", "Quality Assurance & Encoding"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Payment Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Payment Failed"
        REFUNDED = "refunded", "Refunded"

    class EncodingStatus(models.TextChoices):
        PENDING = "pending", "Pending Encoding"
        ENCODED = "encoded", "NFC & QR Encoded"
        VERIFIED = "verified", "Hardware Verified"
        FAILED = "failed", "Encoding Failed"

    order_number = models.CharField(max_length=50, unique=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="physical_card_orders",
    )
    digital_card = models.ForeignKey(
        DigitalCard,
        on_delete=models.CASCADE,
        related_name="physical_orders",
    )
    template = models.ForeignKey(
        CardTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    card_material = models.CharField(
        max_length=30,
        choices=Material.choices,
        default=Material.PVC_MATTE,
    )
    custom_name_on_card = models.CharField(max_length=120)
    custom_headline = models.CharField(max_length=160, blank=True, default="")
    custom_logo = models.ImageField(
        upload_to="digital_card/physical_orders/",
        blank=True,
        null=True,
    )

    nfc_card = models.OneToOneField(
        NFCCard,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="physical_order",
    )
    nfc_encoding_status = models.CharField(
        max_length=20,
        choices=EncodingStatus.choices,
        default=EncodingStatus.PENDING,
    )

    order_status = models.CharField(
        max_length=30,
        choices=OrderStatus.choices,
        default=OrderStatus.PLACED,
        db_index=True,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True,
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=999.00)

    # Shipping details
    shipping_name = models.CharField(max_length=120)
    shipping_phone = models.CharField(max_length=20)
    shipping_address = models.TextField()
    shipping_city = models.CharField(max_length=80)
    shipping_state = models.CharField(max_length=80)
    shipping_pincode = models.CharField(max_length=20)
    tracking_number = models.CharField(max_length=100, blank=True, default="")
    courier_name = models.CharField(max_length=100, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Physical Card Order"
        verbose_name_plural = "Physical Card Orders"

    def __str__(self):
        return f"{self.order_number} - {self.custom_name_on_card} ({self.get_card_material_display()})"

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"NFC-ORD-{secrets.token_hex(4).upper()}"
        super().save(*args, **kwargs)


# =========================================================
# STEP 7: EXTENSIBLE FEATURE & ADD-ON REGISTRY
# =========================================================
class CardAddon(models.Model):
    key = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    allowed_profile_types = models.JSONField(
        default=list,
        blank=True,
        help_text="List of profile types allowed to use this add-on. Empty means all.",
    )
    compatible_plans = models.ManyToManyField(
        "billing.Plan",
        blank=True,
        related_name="card_addons",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "Card Add-on"
        verbose_name_plural = "Card Add-ons"

    def __str__(self):
        return f"{self.name} ({self.key}) - ₹{self.price}"


class UserAddonEntitlement(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="card_addon_entitlements",
    )
    addon = models.ForeignKey(
        CardAddon,
        on_delete=models.CASCADE,
        related_name="user_entitlements",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "addon")
        verbose_name = "User Add-on Entitlement"
        verbose_name_plural = "User Add-on Entitlements"

    def __str__(self):
        return f"{self.user} -> {self.addon.name} (Active: {self.is_active})"


# =========================================================
# STEP 8: SHOP NFC POINT ARCHITECTURE (Self-Checkout Point)
# =========================================================
class ShopNFCPoint(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        MAINTENANCE = "maintenance", "Under Maintenance"

    point_uid = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text="Secure hardware identifier encoded on shop physical NFC counter point (e.g. SHOP-NFC-001).",
    )
    digital_card = models.ForeignKey(
        DigitalCard,
        on_delete=models.CASCADE,
        related_name="shop_nfc_points",
        help_text="Digital card / Business profile associated with this shop counter.",
    )
    label = models.CharField(max_length=120, default="Counter 1 NFC Tap Point")
    kiosk_id = models.CharField(max_length=40, default="KIOSK-1", help_text="Associated Self-Checkout Kiosk ID.")
    location_note = models.CharField(max_length=200, blank=True, default="", help_text="e.g. Entrance Gate, Billing Counter A")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    tap_count = models.PositiveIntegerField(default=0)
    last_tapped_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Shop NFC Point"
        verbose_name_plural = "Shop NFC Points"

    def __str__(self):
        return f"{self.point_uid} - {self.label} ({self.digital_card.title})"

    def record_tap(self):
        from django.utils import timezone
        self.tap_count = models.F("tap_count") + 1
        self.last_tapped_at = timezone.now()
        self.save(update_fields=["tap_count", "last_tapped_at"])

    def get_tap_url(self):
        from django.urls import reverse
        return reverse("digital_card:shop_nfc_tap", kwargs={"point_uid": self.point_uid})
