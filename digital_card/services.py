import base64
from io import BytesIO
import logging
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.colormasks import SolidFillColorMask

from .models import UniversalProfile, DigitalCard, CardTemplate, CardBlock
from .registry import registry

logger = logging.getLogger(__name__)


def generate_qr_data_uri(content: str, fill_color: tuple = (15, 23, 42), back_color: tuple = (255, 255, 255)) -> str:
    """Generate a crisp base64 PNG data URI for any string/URL."""
    if not content:
        return ""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(content)
    qr.make(fit=True)
    img = qr.make_image(fill_color=fill_color, back_color=back_color)
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    data_b64 = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{data_b64}"


def generate_card_qr_data_uri(card: DigitalCard, base_url: str = "") -> str:
    """Generate a QR for the canonical public card URL.

    Older callers passed a request object directly. Convert it with
    build_absolute_uri instead of encoding the request representation.
    """
    public_path = card.get_public_url()
    if hasattr(base_url, "build_absolute_uri"):
        card_url = base_url.build_absolute_uri(public_path)
    elif base_url:
        card_url = f"{str(base_url).rstrip('/')}{public_path}"
    else:
        card_url = public_path
    return generate_qr_data_uri(card_url)


def generate_vcard_content(profile: UniversalProfile, card: DigitalCard, request=None) -> str:
    """
    Generate an RFC 6350 compliant vCard 3.0 string for 1-click mobile contact saving.
    Guaranteed clean: No internal ERP IDs, invoices, or ledger data.
    """
    card_url = request.build_absolute_uri(card.get_public_url()) if request else f"/card/{card.slug}/"
    vcard_lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN:{profile.display_name}",
        f"N:{profile.display_name};;;;",
    ]

    if profile.headline:
        vcard_lines.append(f"TITLE:{profile.headline}")

    business = profile.metadata.get("business_name") or (
        profile.display_name if profile.profile_type == UniversalProfile.ProfileType.BUSINESS else ""
    )
    if business:
        vcard_lines.append(f"ORG:{business}")

    if profile.phone:
        vcard_lines.append(f"TEL;TYPE=CELL,VOICE:{profile.phone}")

    if profile.whatsapp and profile.whatsapp != profile.phone:
        vcard_lines.append(f"TEL;TYPE=WORK,VOICE:{profile.whatsapp}")

    if profile.email:
        vcard_lines.append(f"EMAIL;TYPE=INTERNET,WORK:{profile.email}")

    if profile.website:
        vcard_lines.append(f"URL;TYPE=WORK:{profile.website}")

    vcard_lines.append(f"URL;TYPE=DIGITAL_CARD:{card_url}")

    if profile.address or profile.city:
        addr = f";;{profile.address};{profile.city};{profile.state};{profile.pincode};{profile.country}"
        vcard_lines.append(f"ADR;TYPE=WORK,POSTAL:{addr}")

    if profile.bio:
        clean_note = profile.bio.replace("\n", "\\n").replace("\r", "")[:300]
        vcard_lines.append(f"NOTE:{clean_note}")

    vcard_lines.append("END:VCARD")
    return "\r\n".join(vcard_lines) + "\r\n"


class UniversalProfileSyncService:
    """
    Universal bridge that maps all existing ERP entities (User, Party, Vendor,
    EmployeeProfile, FieldAgent, Lead) to UniversalProfile and DigitalCard.
    """

    @classmethod
    def sync_from_user(cls, user, profile_type=UniversalProfile.ProfileType.PERSONAL) -> UniversalProfile:
        display_name = user.get_full_name() or user.username or user.email
        ct = ContentType.objects.get_for_model(user)
        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct,
            object_id=user.id,
            defaults={
                "owner": user,
                "profile_type": profile_type,
                "display_name": display_name,
                "email": user.email or "",
                "phone": getattr(user, "mobile", "") or "",
                "headline": f"{user.role.title()} @ JaisTech" if hasattr(user, "role") and user.role else "Team Member",
            },
        )
        return profile

    @classmethod
    def sync_from_crm_customer(cls, customer) -> UniversalProfile:
        """Sync a logged-in CRM customer without creating a second identity."""
        ct = ContentType.objects.get_for_model(customer)
        user = customer.user
        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct, object_id=customer.id,
            defaults={"owner": user, "profile_type": UniversalProfile.ProfileType.CUSTOMER,
                "display_name": user.get_full_name() or user.username or user.email,
                "email": user.email or "", "phone": getattr(user, "mobile", "") or "",
                "headline": "Customer Profile", "metadata": {"crm_customer_id": customer.id}},
        )
        return profile
    @classmethod
    def sync_from_party(cls, party) -> UniversalProfile:
        ct = ContentType.objects.get_for_model(party)
        p_type = (
            UniversalProfile.ProfileType.CUSTOMER
            if party.party_type == "customer"
            else UniversalProfile.ProfileType.VENDOR
        )
        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct,
            object_id=party.id,
            defaults={
                "owner": party.owner,
                "profile_type": p_type,
                "display_name": party.name,
                "phone": party.mobile or "",
                "whatsapp": party.whatsapp_number or party.mobile or "",
                "email": party.email or "",
                "address": party.address or "",
                "headline": f"{party.get_party_type_display()} Partner",
                "metadata": {
                    "gst": party.gst or "",
                    "upi_id": party.upi_id or "",
                    "party_id": party.id,
                },
            },
        )
        return profile

    @classmethod
    def sync_from_vendor(cls, vendor) -> UniversalProfile:
        ct = ContentType.objects.get_for_model(vendor)
        support_phone = ""
        support_email = ""
        address = ""
        city = ""
        state = ""
        try:
            if hasattr(vendor, "store_settings") and vendor.store_settings:
                support_phone = getattr(vendor.store_settings, "support_phone", "")
                support_email = getattr(vendor.store_settings, "support_email", "")
                address = getattr(vendor.store_settings, "address_line1", "")
                city = getattr(vendor.store_settings, "city", "")
                state = getattr(vendor.store_settings, "state", "")
        except Exception:
            pass

        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct,
            object_id=vendor.id,
            defaults={
                "owner": getattr(vendor, "owner", None),
                "profile_type": UniversalProfile.ProfileType.VENDOR,
                "display_name": getattr(vendor, "name", "Vendor Store"),
                "phone": support_phone or getattr(getattr(vendor, "owner", None), "mobile", "") or "",
                "email": support_email or (getattr(vendor.owner, "email", "") if getattr(vendor, "owner", None) else ""),
                "website": f"https://{vendor.subdomain}.billentra.com" if getattr(vendor, "subdomain", None) else "",
                "address": address,
                "city": city,
                "state": state,
                "headline": f"Official Store ({getattr(vendor, 'subdomain', '')})",
                "metadata": {
                    "subdomain": getattr(vendor, "subdomain", ""),
                    "vendor_id": getattr(vendor, "id", None),
                    "business_name": getattr(vendor, "name", ""),
                },
            },
        )
        return profile

    @classmethod
    def sync_from_employee(cls, employee) -> UniversalProfile:
        ct = ContentType.objects.get_for_model(employee)
        user = getattr(employee, "user", None)
        display_name = user.get_full_name() or user.username or user.email if user else "Employee"
        designation = ""
        department = ""
        try:
            if getattr(employee, "designation", None):
                designation = employee.designation.title
            if getattr(employee, "department", None):
                department = employee.department.name
        except Exception:
            pass

        headline = f"{designation} - {department}" if (designation and department) else (designation or "Staff Member")
        tenant = None
        try:
            tenant = employee.tenant
        except Exception:
            pass

        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct,
            object_id=employee.id,
            defaults={
                "owner": user,
                "tenant": tenant,
                "profile_type": UniversalProfile.ProfileType.EMPLOYEE,
                "display_name": display_name,
                "headline": headline,
                "email": getattr(user, "email", "") if user else "",
                "phone": getattr(user, "mobile", "") if user else "",
                "metadata": {
                    "employee_code": getattr(employee, "employee_code", ""),
                    "worker_type": getattr(employee, "worker_type", ""),
                },
            },
        )
        return profile

    @classmethod
    def sync_from_field_agent(cls, agent) -> UniversalProfile:
        ct = ContentType.objects.get_for_model(agent)
        user = agent.user
        display_name = user.get_full_name() or user.username or f"Agent {agent.id}"
        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct,
            object_id=agent.id,
            defaults={
                "owner": user,
                "profile_type": UniversalProfile.ProfileType.SALES_AGENT,
                "display_name": display_name,
                "headline": f"Field Sales Agent ({agent.role.title()})",
                "phone": agent.mobile or getattr(user, "mobile", "") or "",
                "email": user.email or "",
                "metadata": {
                    "agent_id": agent.id,
                    "role": agent.role,
                },
            },
        )
        return profile

    @classmethod
    def sync_from_lead(cls, lead) -> UniversalProfile:
        ct = ContentType.objects.get_for_model(lead)
        profile, _ = UniversalProfile.objects.update_or_create(
            content_type=ct,
            object_id=lead.id,
            defaults={
                "owner": lead.created_by or lead.assigned_to,
                "profile_type": UniversalProfile.ProfileType.LEAD,
                "display_name": lead.name or f"Lead {lead.mobile}",
                "headline": f"Prospective Client ({lead.get_status_display()})",
                "phone": lead.mobile or "",
                "email": lead.email or "",
                "metadata": {
                    "source": lead.source,
                    "lead_id": lead.id,
                    "status": lead.status,
                },
            },
        )
        return profile


def ensure_system_card_templates():
    """Ensure standard built-in themes exist."""
    templates = [
        {
            "name": "Modern Glassmorphic Aurora",
            "slug": "modern",
            "theme_mode": CardTemplate.ThemeMode.MODERN,
            "primary_color": "#6366f1",
            "accent_color": "#06b6d4",
            "background_color": "#0a0f1d",
            "card_bg": "rgba(30, 41, 59, 0.70)",
            "font_family": "'Inter', -apple-system, sans-serif",
        },
        {
            "name": "Professional Corporate Slate",
            "slug": "professional",
            "theme_mode": CardTemplate.ThemeMode.PROFESSIONAL,
            "primary_color": "#2563eb",
            "accent_color": "#3b82f6",
            "background_color": "#0f172a",
            "card_bg": "rgba(15, 23, 42, 0.85)",
            "font_family": "'Inter', -apple-system, sans-serif",
        },
        {
            "name": "Executive Obsidian Business",
            "slug": "business",
            "theme_mode": CardTemplate.ThemeMode.BUSINESS,
            "primary_color": "#d97706",
            "accent_color": "#f59e0b",
            "background_color": "#050811",
            "card_bg": "rgba(18, 24, 38, 0.90)",
            "font_family": "'Outfit', -apple-system, sans-serif",
        },
        {
            "name": "Clean Swiss Minimalist",
            "slug": "minimal",
            "theme_mode": CardTemplate.ThemeMode.MINIMAL,
            "primary_color": "#0f172a",
            "accent_color": "#475569",
            "background_color": "#f8fafc",
            "card_bg": "#ffffff",
            "font_family": "'Inter', -apple-system, sans-serif",
        },
        {
            "name": "Luxe Champagne Premium",
            "slug": "premium",
            "theme_mode": CardTemplate.ThemeMode.PREMIUM,
            "primary_color": "#e11d48",
            "accent_color": "#fb7185",
            "background_color": "#180612",
            "card_bg": "rgba(43, 15, 33, 0.85)",
            "font_family": "'Outfit', -apple-system, sans-serif",
        },
        {
            "name": "Personal Creative Portfolio",
            "slug": "personal",
            "theme_mode": CardTemplate.ThemeMode.PERSONAL,
            "primary_color": "#8b5cf6",
            "accent_color": "#ec4899",
            "background_color": "#110826",
            "card_bg": "rgba(35, 17, 72, 0.80)",
            "font_family": "'Outfit', -apple-system, sans-serif",
        },
        {
            "name": "Retail Storefront Shop",
            "slug": "shop",
            "theme_mode": CardTemplate.ThemeMode.SHOP,
            "primary_color": "#059669",
            "accent_color": "#10b981",
            "background_color": "#051711",
            "card_bg": "rgba(13, 38, 29, 0.85)",
            "font_family": "'Inter', -apple-system, sans-serif",
        },
        {
            "name": "Service Business & Appointments",
            "slug": "service_business",
            "theme_mode": CardTemplate.ThemeMode.SERVICE_BUSINESS,
            "primary_color": "#0284c7",
            "accent_color": "#0ea5e9",
            "background_color": "#0b1528",
            "card_bg": "rgba(16, 32, 59, 0.85)",
            "font_family": "'Inter', -apple-system, sans-serif",
        },
        # Legacy aliases
        {
            "name": "Glassmorphic Aurora",
            "slug": "glassmorphic",
            "theme_mode": CardTemplate.ThemeMode.GLASSMORHIC,
            "primary_color": "#6366f1",
            "accent_color": "#06b6d4",
            "background_color": "#0a0f1d",
            "card_bg": "rgba(30, 41, 59, 0.70)",
            "font_family": "'Inter', -apple-system, sans-serif",
        },
        {
            "name": "Dark Sleek Studio",
            "slug": "dark_sleek",
            "theme_mode": CardTemplate.ThemeMode.DARK_SLEEK,
            "primary_color": "#38bdf8",
            "accent_color": "#f59e0b",
            "background_color": "#050811",
            "card_bg": "rgba(15, 23, 42, 0.85)",
            "font_family": "'Outfit', -apple-system, sans-serif",
        },
    ]

    for t_data in templates:
        CardTemplate.objects.get_or_create(slug=t_data["slug"], defaults=t_data)


def create_default_digital_card(profile: UniversalProfile, template_slug: str = "modern") -> DigitalCard:
    """Create a DigitalCard for a profile and auto-populate all 17 default blocks."""
    ensure_system_card_templates()
    template = CardTemplate.objects.filter(slug=template_slug).first() or CardTemplate.objects.filter(slug="glassmorphic").first()

    card, created = DigitalCard.objects.get_or_create(
        profile=profile,
        defaults={
            "title": f"{profile.display_name} - Digital Profile",
            "template": template,
            "is_active": True,
            "visibility": DigitalCard.Visibility.PUBLIC,
        },
    )

    # Initialize standard blocks if card was newly created or has no blocks
    if card.blocks.count() == 0:
        for block_def in registry.all():
            CardBlock.objects.create(
                card=card,
                block_type=block_def.block_type,
                title=block_def.label,
                order=block_def.default_order,
                is_visible=True,
                config=block_def.default_config.copy(),
            )

    return card


def regenerate_card_qr_token(card: DigitalCard, requested_by=None) -> tuple[str, str]:
    """
    Security rotation: Regenerate card slug and security token to invalidate old shared QR links.
    Returns (new_slug, new_security_token).
    """
    import secrets
    from django.utils.text import slugify

    old_slug = card.slug
    base = slugify(card.title or card.profile.display_name or "card")[:28]
    new_token = secrets.token_hex(4)
    new_slug = f"{base}-{new_token}"
    new_security_token = secrets.token_urlsafe(24)

    card.slug = new_slug
    card.security_token = new_security_token
    card.save(update_fields=["slug", "security_token", "updated_at"])

    # Record analytics / security event
    from .models import CardAnalytics
    CardAnalytics.objects.create(
        card=card,
        event_type="view",  # Log event
        metadata={
            "action": "qr_token_regenerated",
            "old_slug": old_slug,
            "new_slug": new_slug,
            "requested_by": getattr(requested_by, "username", "system"),
        },
    )
    return new_slug, new_security_token




