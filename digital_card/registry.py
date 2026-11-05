import logging
from typing import Any, Dict, List, Optional, Type
from django.db import models

logger = logging.getLogger(__name__)


class BaseCardBlock:
    """Base class for all pluggable digital card blocks."""

    block_type: str = ""
    label: str = ""
    icon: str = "bi-square"
    description: str = ""
    default_order: int = 100
    default_config: Dict[str, Any] = {}

    def get_context(self, card, profile, config: Dict[str, Any]) -> Dict[str, Any]:
        """Produce the rendering context for this block in the public card."""
        merged_config = {**self.default_config, **config}
        return {
            "block_type": self.block_type,
            "label": self.label,
            "icon": self.icon,
            "config": merged_config,
            "profile": profile,
            "card": card,
        }

    def validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize and validate block config against unauthorized inputs."""
        sanitized = {}
        for key, val in config.items():
            if isinstance(val, (str, int, float, bool, list, dict)) and not key.startswith("_"):
                sanitized[key] = val
        return sanitized


class ProfileHeaderBlock(BaseCardBlock):
    block_type = "profile_header"
    label = "Profile Header"
    icon = "bi-person-badge"
    description = "Avatar, cover banner, display name, badge, and professional headline."
    default_order = 10

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        ctx["display_name"] = profile.display_name
        ctx["headline"] = profile.headline
        ctx["avatar"] = profile.get_avatar()
        ctx["cover"] = profile.get_cover()
        ctx["logo"] = profile.get_logo()
        ctx["profile_badge"] = profile.get_profile_type_display()
        return ctx


class AboutBlock(BaseCardBlock):
    block_type = "about"
    label = "About / Bio"
    icon = "bi-info-circle"
    description = "Professional summary, biography, company background."
    default_order = 20

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        ctx["bio"] = profile.bio or config.get("custom_bio", "")
        return ctx


class ContactBlock(BaseCardBlock):
    block_type = "contact"
    label = "Direct Call & SMS"
    icon = "bi-telephone"
    description = "Quick one-click telephone dialer and SMS buttons."
    default_order = 30

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        phone = profile.phone or config.get("phone", "")
        ctx["phone"] = phone
        clean_phone = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
        ctx["tel_url"] = f"tel:{clean_phone}" if clean_phone else ""
        ctx["sms_url"] = f"sms:{clean_phone}" if clean_phone else ""
        return ctx


class WhatsAppBlock(BaseCardBlock):
    block_type = "whatsapp"
    label = "WhatsApp Direct"
    icon = "bi-whatsapp"
    description = "Direct chat link with prefilled greetings."
    default_order = 40

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        wa = profile.whatsapp or profile.phone or config.get("whatsapp", "")
        digits = "".join(ch for ch in wa if ch.isdigit())
        if len(digits) == 10:
            digits = "91" + digits  # Default India code if 10 digits
        greeting = config.get("greeting", f"Hello {profile.display_name}, I saw your digital card!")
        import urllib.parse
        ctx["whatsapp_url"] = f"https://wa.me/{digits}?text={urllib.parse.quote(greeting)}" if digits else ""
        ctx["display_number"] = wa
        return ctx


class EmailBlock(BaseCardBlock):
    block_type = "email"
    label = "Email Address"
    icon = "bi-envelope"
    description = "Direct email button with optional subject."
    default_order = 50

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        email = profile.email or config.get("email", "")
        ctx["email"] = email
        ctx["mailto_url"] = f"mailto:{email}" if email else ""
        return ctx


class WebsiteBlock(BaseCardBlock):
    block_type = "website"
    label = "Website & Store"
    icon = "bi-globe2"
    description = "Official website, landing page, or online shop URL."
    default_order = 60

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        url = profile.website or config.get("website", "")
        if url and not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        ctx["website_url"] = url
        return ctx


class SocialLinksBlock(BaseCardBlock):
    block_type = "social_links"
    label = "Social Profiles"
    icon = "bi-share"
    description = "Instagram, LinkedIn, YouTube, Facebook, Twitter/X, GitHub."
    default_order = 70

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        links = {**profile.social_links, **config.get("links", {})}
        formatted_links = []
        platform_icons = {
            "instagram": ("bi-instagram", "#E1306C"),
            "linkedin": ("bi-linkedin", "#0A66C2"),
            "facebook": ("bi-facebook", "#1877F2"),
            "youtube": ("bi-youtube", "#FF0000"),
            "twitter": ("bi-twitter-x", "#000000"),
            "x": ("bi-twitter-x", "#000000"),
            "telegram": ("bi-telegram", "#24A1DE"),
            "github": ("bi-github", "#333333"),
        }
        for name, url in links.items():
            if url:
                norm_name = name.lower()
                icon, color = platform_icons.get(norm_name, ("bi-link-45deg", "#6366f1"))
                formatted_links.append({
                    "name": name.capitalize(),
                    "url": url if url.startswith("http") else f"https://{url}",
                    "icon": icon,
                    "color": color,
                })
        ctx["social_items"] = formatted_links
        return ctx


class LocationBlock(BaseCardBlock):
    block_type = "location"
    label = "Map & Location"
    icon = "bi-geo-alt"
    description = "Address with 1-click Google Maps navigation."
    default_order = 80

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        addr_parts = [p for p in [profile.address, profile.city, profile.state, profile.pincode, profile.country] if p]
        full_address = ", ".join(addr_parts)
        ctx["address"] = full_address
        import urllib.parse
        if profile.latitude and profile.longitude:
            ctx["maps_url"] = f"https://www.google.com/maps/search/?api=1&query={profile.latitude},{profile.longitude}"
        elif full_address:
            ctx["maps_url"] = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(full_address)}"
        else:
            ctx["maps_url"] = ""
        return ctx


class GalleryBlock(BaseCardBlock):
    block_type = "gallery"
    label = "Photo Gallery"
    icon = "bi-images"
    description = "Showcase project photos, store interiors, and portfolio."
    default_order = 90
    default_config = {"images": []}

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        images = config.get("images", [])
        ctx["gallery_images"] = images
        return ctx


class VideoBlock(BaseCardBlock):
    block_type = "video"
    label = "Featured Video"
    icon = "bi-play-circle"
    description = "Embedded YouTube, Vimeo, or promotional reel video."
    default_order = 100

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        video_url = config.get("video_url", "")
        embed_url = video_url
        if "youtube.com/watch?v=" in video_url:
            v_id = video_url.split("watch?v=")[-1].split("&")[0]
            embed_url = f"https://www.youtube-nocookie.com/embed/{v_id}"
        elif "youtu.be/" in video_url:
            v_id = video_url.split("youtu.be/")[-1].split("?")[0]
            embed_url = f"https://www.youtube-nocookie.com/embed/{v_id}"
        ctx["video_url"] = video_url
        ctx["embed_url"] = embed_url
        return ctx


class ProductsBlock(BaseCardBlock):
    block_type = "products"
    label = "Featured Products"
    icon = "bi-box-seam"
    description = "Showcase catalog products directly from ERP inventory with instant Buy Now."
    default_order = 110

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        product_items = []
        # Pull real products from commerce.models.Product (ERP source of truth)
        try:
            from commerce.models import Product as CommerceProduct
            owner = profile.owner
            qs = CommerceProduct.objects.filter(stock__gt=0)
            if owner:
                qs = qs.filter(models.Q(owner=owner) | models.Q(owner__isnull=True))
            for p in qs[:8]:
                product_items.append({
                    "id": p.id,
                    "name": p.name,
                    "price": str(p.price),
                    "stock": p.stock,
                    "sku": p.sku,
                    "image": p.image.url if (p.image and hasattr(p.image, 'url')) else "",
                    "description": p.description[:100] if p.description else "",
                })
        except Exception:
            pass

        if not product_items:
            # Fallback to products.models.Product if exists
            try:
                from products.models import Product as ErpProduct
                qs = ErpProduct.objects.filter(is_active=True)[:8]
                for p in qs:
                    product_items.append({
                        "id": p.id,
                        "name": p.name,
                        "price": str(p.b2c_price or p.mrp or "0.00"),
                        "stock": 10,
                        "sku": p.sku,
                        "image": "",
                        "description": p.description[:100] if p.description else "",
                    })
            except Exception:
                pass

        if not product_items and "custom_products" in config:
            product_items = config["custom_products"]

        ctx["products"] = product_items
        return ctx


class ServicesBlock(BaseCardBlock):
    block_type = "services"
    label = "Offered Services"
    icon = "bi-briefcase"
    description = "Highlight key enterprise or professional services."
    default_order = 120
    default_config = {
        "services": [
            {"title": "Consulting & Audit", "description": "End-to-end technical and business assessment."},
            {"title": "Enterprise Delivery", "description": "Tailored onboarding, training, and 24/7 SLA."},
        ]
    }

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        ctx["services"] = config.get("services", self.default_config["services"])
        return ctx


class EventsBlock(BaseCardBlock):
    block_type = "events"
    label = "Upcoming Events"
    icon = "bi-calendar-event"
    description = "Webinars, live workshops, trade expos, store launches."
    default_order = 130

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        ctx["events"] = config.get("events", [
            {"title": "Product Launch & Live Expo", "date": "Next Saturday, 5 PM", "location": "Virtual / Main Hall", "badge": "Open for All"}
        ])
        return ctx


class OffersBlock(BaseCardBlock):
    block_type = "offers"
    label = "Special Offers"
    icon = "bi-tag"
    description = "Festival discounts, coupon codes, and limited-time deals."
    default_order = 140

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        ctx["offers"] = config.get("offers", [
            {"title": "Welcome Discount", "code": "CARD10", "discount": "10% OFF on all orders", "valid": "Limited Time"}
        ])
        return ctx


class QRBlock(BaseCardBlock):
    block_type = "qr"
    label = "Digital Card QR Code"
    icon = "bi-qr-code"
    description = "Instant scan-to-save QR code directly on the card."
    default_order = 150

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        from digital_card.services import generate_card_qr_data_uri
        ctx["qr_data_uri"] = generate_card_qr_data_uri(card)
        return ctx


class PaymentBlock(BaseCardBlock):
    block_type = "payment"
    label = "UPI / Bank Payment"
    icon = "bi-cash-coin"
    description = "Instant PAY button, dynamic UPI QR code, and bank transfer details."
    default_order = 160

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        upi_id = config.get("upi_id") or profile.metadata.get("upi_id", "")
        bank_info = config.get("bank_info", "")
        import urllib.parse
        name_enc = urllib.parse.quote(profile.display_name)
        upi_uri = f"upi://pay?pa={upi_id}&pn={name_enc}&cu=INR" if upi_id else ""
        from digital_card.services import generate_qr_data_uri
        qr_uri = generate_qr_data_uri(upi_uri) if upi_uri else ""

        ctx["upi_id"] = upi_id
        ctx["upi_uri"] = upi_uri
        ctx["payment_qr_data_uri"] = qr_uri
        ctx["bank_info"] = bank_info
        ctx["pay_button_enabled"] = True
        return ctx


class FooterBlock(BaseCardBlock):
    block_type = "footer"
    label = "Footer & Branding"
    icon = "bi-info-square"
    description = "Copyright, powered-by badge, and save vCard action."
    default_order = 170

    def get_context(self, card, profile, config):
        ctx = super().get_context(card, profile, config)
        ctx["business_name"] = profile.metadata.get("business_name") or profile.display_name
        ctx["vcard_url"] = f"/card/{card.slug}/vcard/"
        return ctx


# ---------------- BLOCK REGISTRY ----------------
class CardBlockRegistry:
    """Thread-safe registry for card blocks."""

    def __init__(self):
        self._registry: Dict[str, BaseCardBlock] = {}

    def register(self, block_class: Type[BaseCardBlock]):
        inst = block_class()
        self._registry[inst.block_type] = inst
        return block_class

    def get(self, block_type: str) -> Optional[BaseCardBlock]:
        return self._registry.get(block_type)

    def all(self) -> List[BaseCardBlock]:
        return sorted(self._registry.values(), key=lambda b: b.default_order)

    def choices(self) -> List[tuple]:
        return [(b.block_type, b.label) for b in self.all()]


registry = CardBlockRegistry()

# Register all standard 17 blocks
registry.register(ProfileHeaderBlock)
registry.register(AboutBlock)
registry.register(ContactBlock)
registry.register(WhatsAppBlock)
registry.register(EmailBlock)
registry.register(WebsiteBlock)
registry.register(SocialLinksBlock)
registry.register(LocationBlock)
registry.register(GalleryBlock)
registry.register(VideoBlock)
registry.register(ProductsBlock)
registry.register(ServicesBlock)
registry.register(EventsBlock)
registry.register(OffersBlock)
registry.register(QRBlock)
registry.register(PaymentBlock)
registry.register(FooterBlock)
