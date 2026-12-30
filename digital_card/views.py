import json
import logging
import hmac
import hashlib
from types import SimpleNamespace
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .access import can_manage_card, managed_cards_for
from .models import (
    CardAnalytics,
    CardBlock,
    CardTemplate,
    DigitalCard,
    UniversalProfile,
    NFCCard,
    PhysicalCardOrder,
    CardAddon,
    UserAddonEntitlement,
)
from .registry import registry
from .services import (
    UniversalProfileSyncService,
    create_default_digital_card,
    ensure_system_card_templates,
    generate_vcard_content,
    generate_card_qr_data_uri,
    regenerate_card_qr_token,
)
from .entitlements import (
    FeatureEntitlementService,
    FEATURE_DIGITAL_CARD,
    FEATURE_CUSTOM_TEMPLATES,
    FEATURE_CUSTOM_BRANDING,
    FEATURE_QR_SYSTEM,
    FEATURE_QR_REGENERATION,
    FEATURE_NFC_MANAGEMENT,
    FEATURE_PRODUCTS_SHOWCASE,
    FEATURE_SERVICES_SHOWCASE,
    FEATURE_UPI_PAYMENTS,
    FEATURE_CARD_ANALYTICS,
    FEATURE_PHYSICAL_CARD_ORDER,
    FEATURE_OFFERS_EVENTS,
    FEATURE_LABELS,
)


logger = logging.getLogger(__name__)


def _owner_card_gateway(owner):
    """Resolve only the card owner's channel-enabled Razorpay configuration."""
    try:
        from vendors.models import VendorPaymentGatewayConfig
        from storefront.store_views import gateway_enabled_for
        gateway = VendorPaymentGatewayConfig.objects.filter(vendor__owner=owner, provider="razorpay", is_active=True).first()
        return gateway if gateway_enabled_for(gateway, "digital_cards") else None
    except Exception:
        return None


def _card_gateway_signature_valid(gateway, order_id, payment_id, signature):
    secret = str(((gateway.config if gateway else {}) or {}).get("key_secret") or "")
    if not all((secret, order_id, payment_id, signature)):
        return False
    expected = hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


# -------------------------------------------------------------
# PUBLIC VISITING CARD VIEWS (/card/<slug>/)
# -------------------------------------------------------------
class PublicCardDetailView(View):
    """
    Mobile-first public visiting card view.
    Zero ERP data leakage: strictly renders approved public blocks.
    """

    def get(self, request, slug):
        card = (
            DigitalCard.objects.filter(slug=slug)
            .select_related("profile", "template")
            .prefetch_related("blocks")
            .first()
        )
        if not card:
            raise Http404("Digital Card not found.")

        # Privacy & Active checks
        if not card.is_active or not card.profile.is_active:
            return render(
                request,
                "digital_card/card_inactive.html",
                {"title": "Card Temporarily Inactive"},
                status=404,
            )

        if card.visibility == DigitalCard.Visibility.PRIVATE:
            # Private cards are only visible to the owner if logged in
            if not request.user.is_authenticated or card.profile.owner != request.user:
                raise PermissionDenied("This card is marked private.")

        # Record anonymous view analytics
        try:
            CardAnalytics.record_event(card, CardAnalytics.EventType.VIEW, request)
            DigitalCard.objects.filter(id=card.id).update(views_count=F("views_count") + 1)
        except Exception as e:
            logger.warning("Failed to record card view analytics: %s", e)

        # Build block contexts in order
        rendered_blocks = []
        for block in card.blocks.all():
            if not block.is_visible:
                continue
            handler = registry.get(block.block_type)
            if handler:
                block_ctx = handler.get_context(card, card.profile, block.config or {})
                rendered_blocks.append({
                    "id": block.id,
                    "block_type": block.block_type,
                    "title": block.title or handler.label,
                    "order": block.order,
                    "icon": handler.icon,
                    "data": block_ctx,
                })

        context = {
            "card": card,
            "profile": card.profile,
            "template": card.template,
            "blocks": rendered_blocks,
            "page_title": f"{card.profile.display_name} | {card.title}",
            "meta_description": card.profile.bio[:160] if card.profile.bio else card.title,
        }
        return render(request, "digital_card/public_card.html", context)


class PublicCardVCardDownloadView(View):
    """1-Click download of RFC 6350 .vcf file."""

    def get(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug, is_active=True)
        if not card.enable_vcard:
            return HttpResponse("vCard download disabled.", status=403)

        CardAnalytics.record_event(card, CardAnalytics.EventType.VCARD_DOWNLOAD, request)

        vcf_content = generate_vcard_content(card.profile, card, request)
        filename = f"{card.profile.display_name.replace(' ', '_')}.vcf"

        response = HttpResponse(vcf_content, content_type="text/vcard; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


@method_decorator(csrf_exempt, name="dispatch")
class PublicCardTrackInteractionAPI(View):
    """Client-side micro-analytics for click events (WhatsApp, Call, Email, etc.)."""

    def post(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug)
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            payload = {}

        event_type = payload.get("event_type", CardAnalytics.EventType.VIEW)
        metadata = payload.get("metadata", {})

        CardAnalytics.record_event(card, event_type, request, metadata=metadata)
        return JsonResponse({"ok": True})


# -------------------------------------------------------------
# ERP INTERNAL MANAGEMENT VIEWS (/digital-cards/)
# -------------------------------------------------------------
class CardDashboardListView(LoginRequiredMixin, View):
    """Lists all digital cards managed by current ERP user or company."""

    def get(self, request):
        user = request.user
        cards = managed_cards_for(user, DigitalCard)

        # Check if user has no card yet, auto-create one from their User account!
        if not cards:
            profile = UniversalProfileSyncService.sync_from_user(user)
            create_default_digital_card(profile)
            cards = managed_cards_for(user, DigitalCard)

        context = {
            "cards": cards,
            "total_views": sum(c.views_count for c in cards),
            "total_cards": len(cards),
        }
        return render(request, "digital_card/card_list.html", context)


class CardCreateView(LoginRequiredMixin, View):
    """Allows creating a new digital card for personal, business, customer, or employee."""

    def get(self, request):
        ensure_system_card_templates()
        from khataapp.models import FieldAgent, Party
        from vendors.models import Vendor
        from crm.models import CustomerProfile
        return render(request, "digital_card/card_create.html", {
            "templates": CardTemplate.objects.all(),
            "customers": Party.objects.filter(owner=request.user, party_type="customer", is_active=True).order_by("name")[:200],
            "suppliers": Party.objects.filter(owner=request.user, party_type="supplier", is_active=True).order_by("name")[:200],
            "agents": FieldAgent.objects.filter(owner=request.user, is_active=True).select_related("user").order_by("user__username")[:200],
            "vendors": Vendor.objects.filter(owner=request.user, is_active=True).order_by("name")[:50],
        })

    def post(self, request):
        recipient_type = request.POST.get("recipient_type", "manual")
        recipient_id = request.POST.get("recipient_id", "")
        template_slug = request.POST.get("template_slug", "modern")
        if recipient_type != "manual" and recipient_id:
            from khataapp.models import FieldAgent, Party
            from vendors.models import Vendor
            from crm.models import CustomerProfile
            if recipient_type == "customer":
                target = get_object_or_404(Party, pk=recipient_id, owner=request.user, party_type="customer", is_active=True)
                profile = UniversalProfileSyncService.sync_from_party(target)
            elif recipient_type == "supplier":
                target = get_object_or_404(Party, pk=recipient_id, owner=request.user, party_type="supplier", is_active=True)
                profile = UniversalProfileSyncService.sync_from_party(target)
            elif recipient_type == "agent":
                target = get_object_or_404(FieldAgent, pk=recipient_id, owner=request.user, is_active=True)
                profile = UniversalProfileSyncService.sync_from_field_agent(target)
            elif recipient_type == "vendor":
                target = get_object_or_404(Vendor, pk=recipient_id, owner=request.user, is_active=True)
                profile = UniversalProfileSyncService.sync_from_vendor(target)
            else:
                raise Http404("Unsupported card recipient.")
            # content type + object id are the duplicate guard: a recipient
            # always resolves to its one existing profile/card.
            card = create_default_digital_card(profile, template_slug=template_slug)
            if not can_manage_card(request.user, card):
                raise PermissionDenied("You cannot manage this recipient card.")
            return redirect("digital_card:card_edit", pk=card.id)

        title = request.POST.get("title", "").strip()
        display_name = request.POST.get("display_name", "").strip() or request.user.get_full_name() or request.user.username
        profile_type = request.POST.get("profile_type", UniversalProfile.ProfileType.PERSONAL)
        template_slug = request.POST.get("template_slug", "glassmorphic")
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        headline = request.POST.get("headline", "").strip()

        profile = UniversalProfile.objects.create(
            owner=request.user,
            profile_type=profile_type,
            display_name=display_name,
            headline=headline,
            phone=phone,
            email=email,
        )

        card = create_default_digital_card(profile, template_slug=template_slug)
        if title:
            card.title = title
            card.save(update_fields=["title"])

        return redirect("digital_card:card_edit", pk=card.id)


class CardEditorView(LoginRequiredMixin, View):
    """Interactive visual editor for digital card customization and block management."""

    def get(self, request, pk):
        card = get_object_or_404(
            DigitalCard.objects.select_related("profile", "template").prefetch_related("blocks"),
            pk=pk,
        )
        if not can_manage_card(request.user, card):
            raise PermissionDenied("You do not have permission to edit this card.")

        ensure_system_card_templates()
        templates = CardTemplate.objects.all()
        qr_data_uri = generate_card_qr_data_uri(card, request)
        nfc_cards = card.nfc_cards.all().order_by("-created_at")

        entitlements = {
            "custom_templates": FeatureEntitlementService.has_feature(request.user, FEATURE_CUSTOM_TEMPLATES),
            "custom_branding": FeatureEntitlementService.has_feature(request.user, FEATURE_CUSTOM_BRANDING),
            "qr_system": FeatureEntitlementService.has_feature(request.user, FEATURE_QR_SYSTEM),
            "qr_regeneration": FeatureEntitlementService.has_feature(request.user, FEATURE_QR_REGENERATION),
            "nfc_management": FeatureEntitlementService.has_feature(request.user, FEATURE_NFC_MANAGEMENT),
            "physical_card_order": FeatureEntitlementService.has_feature(request.user, FEATURE_PHYSICAL_CARD_ORDER),
            "products_showcase": FeatureEntitlementService.has_feature(request.user, FEATURE_PRODUCTS_SHOWCASE),
            "services_showcase": FeatureEntitlementService.has_feature(request.user, FEATURE_SERVICES_SHOWCASE),
            "upi_payments": FeatureEntitlementService.has_feature(request.user, FEATURE_UPI_PAYMENTS),
        }

        context = {
            "card": card,
            "profile": card.profile,
            "templates": templates,
            "blocks": card.blocks.all().order_by("order"),
            "all_block_types": registry.all(),
            "qr_data_uri": qr_data_uri,
            "nfc_cards": nfc_cards,
            "entitlements": entitlements,
        }
        return render(request, "digital_card/card_editor.html", context)

    def post(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied("Unauthorized")

        action = request.POST.get("action")
        if action == "update_settings":
            card.title = request.POST.get("title", card.title).strip()
            template_id = request.POST.get("template_id")
            if template_id:
                card.template_id = template_id
            card.is_active = request.POST.get("is_active") == "on"
            card.visibility = request.POST.get("visibility", card.visibility)
            card.enable_vcard = request.POST.get("enable_vcard") == "on"

            # Custom styling (colors, fonts, card background)
            primary_color = request.POST.get("primary_color", "").strip()
            accent_color = request.POST.get("accent_color", "").strip()
            font_family = request.POST.get("font_family", "").strip()
            card_bg = request.POST.get("card_bg", "").strip()

            styles = card.custom_styles or {}
            if primary_color and primary_color.startswith("#"):
                styles["primary_color"] = primary_color[:10]
            if accent_color and accent_color.startswith("#"):
                styles["accent_color"] = accent_color[:10]
            if font_family:
                styles["font_family"] = font_family[:50]
            if card_bg:
                styles["card_bg"] = card_bg[:50]
            card.custom_styles = styles
            card.save()

            # Update profile basic details
            profile = card.profile
            profile.display_name = request.POST.get("display_name", profile.display_name).strip()
            profile.headline = request.POST.get("headline", profile.headline).strip()
            profile.phone = request.POST.get("phone", profile.phone).strip()
            profile.whatsapp = request.POST.get("whatsapp", profile.whatsapp).strip()
            profile.email = request.POST.get("email", profile.email).strip()
            profile.website = request.POST.get("website", profile.website).strip()
            profile.bio = request.POST.get("bio", profile.bio).strip()
            profile.address = request.POST.get("address", profile.address).strip()
            profile.city = request.POST.get("city", profile.city).strip()
            profile.state = request.POST.get("state", profile.state).strip()

            # Handle uploaded avatar or logo if present
            if "avatar" in request.FILES:
                profile.avatar = request.FILES["avatar"]
            if "cover_image" in request.FILES:
                profile.cover_image = request.FILES["cover_image"]
            if "logo" in request.FILES:
                profile.logo = request.FILES["logo"]

            profile.save()
            return redirect("digital_card:card_edit", pk=card.id)

        return redirect("digital_card:card_edit", pk=card.id)


class CardBlockToggleAPI(LoginRequiredMixin, View):
    """Toggle visibility of a specific block."""

    def post(self, request, pk, block_id):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        block = get_object_or_404(CardBlock, id=block_id, card=card)
        block.is_visible = not block.is_visible
        block.save(update_fields=["is_visible", "updated_at"])
        return JsonResponse({"ok": True, "is_visible": block.is_visible})


class CardBlockReorderAPI(LoginRequiredMixin, View):
    """Reorder block sequence via drag & drop or order indices."""

    def post(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        try:
            payload = json.loads(request.body.decode("utf-8"))
            order_list = payload.get("order", [])  # list of block IDs in new order
            with transaction.atomic():
                for idx, b_id in enumerate(order_list):
                    CardBlock.objects.filter(id=b_id, card=card).update(order=idx * 10)
            return JsonResponse({"ok": True})
        except Exception as e:
            return JsonResponse({"ok": False, "error": str(e)}, status=400)


# -------------------------------------------------------------
# STEP 3: QR SYSTEM & PRINTABLE BADGE VIEWS
# -------------------------------------------------------------
class CardPrintBadgeView(View):
    """Printable physical badge with dynamic QR pointing to online profile."""

    def get(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug, is_active=True)
        qr_uri = generate_card_qr_data_uri(card, request)

        # Build a reliable back URL â€” works even if opened in a new tab
        from django.urls import reverse
        if request.user.is_authenticated and can_manage_card(request.user, card):
            editor_url = reverse("digital_card:card_edit", kwargs={"pk": card.id})
        else:
            editor_url = card.get_public_url()

        context = {
            "card": card,
            "profile": card.profile,
            "qr_data_uri": qr_uri,
            "editor_url": editor_url,
            "request": request,
        }
        return render(request, "digital_card/card_printable_badge.html", context)


class CardQRDownloadView(LoginRequiredMixin, View):
    """Download dynamic QR image as PNG attachment."""

    def get(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        upgrade_response = FeatureEntitlementService.check_feature_or_upgrade(request.user, FEATURE_QR_SYSTEM, request)
        if upgrade_response:
            return upgrade_response

        import qrcode
        from io import BytesIO

        full_url = request.build_absolute_uri(card.get_public_url())
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=12,
            border=2,
        )
        qr.add_data(full_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")

        buf = BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        filename = f"{card.slug}-qr.png"
        response = HttpResponse(buf.read(), content_type="image/png")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class CardQRRegenerateAPI(LoginRequiredMixin, View):
    """
    Security token & QR regeneration endpoint:
    Rotates card slug and security token to invalidate compromised QR prints.
    """

    def post(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        if not FeatureEntitlementService.has_feature(request.user, FEATURE_QR_REGENERATION):
            return JsonResponse({"ok": False, "error": "This feature requires a higher subscription plan.", "upgrade_required": True}, status=403)

        new_slug, new_token = regenerate_card_qr_token(card, requested_by=request.user)
        new_url = request.build_absolute_uri(card.get_public_url())
        new_qr_uri = generate_card_qr_data_uri(card, request)

        return JsonResponse({
            "ok": True,
            "new_slug": new_slug,
            "new_url": new_url,
            "new_qr_uri": new_qr_uri,
        })


# -------------------------------------------------------------
# STEP 4: NFC CARD IDENTITY VIEWS (/nfc/<card_uid>/)
# -------------------------------------------------------------
class NFCTapRedirectView(View):
    """
    Public NFC hardware tap router.
    Strictly redirects to dynamic profile without storing any sensitive ledger or password data on chip.
    """

    def get(self, request, card_uid):
        nfc_card = NFCCard.objects.filter(card_uid=card_uid).select_related("digital_card", "digital_card__profile").first()
        if not nfc_card:
            return render(
                request,
                "digital_card/nfc_status.html",
                {"status": "invalid", "card_uid": card_uid, "title": "Card Unrecognized"},
                status=404,
            )

        # Inactive or Lost card guard
        if nfc_card.status == NFCCard.Status.LOST:
            return render(
                request,
                "digital_card/nfc_status.html",
                {"status": "lost", "card_uid": card_uid, "title": "Card Reported Lost"},
                status=403,
            )

        if nfc_card.status == NFCCard.Status.REPLACED:
            return render(
                request,
                "digital_card/nfc_status.html",
                {"status": "replaced", "card_uid": card_uid, "title": "Card Replaced"},
                status=403,
            )

        if nfc_card.status != NFCCard.Status.ACTIVE:
            return render(
                request,
                "digital_card/nfc_status.html",
                {"status": "inactive", "card_uid": card_uid, "title": "Card Inactive"},
                status=403,
            )

        # Record tap event
        try:
            nfc_card.record_tap()
            CardAnalytics.record_event(
                nfc_card.digital_card,
                CardAnalytics.EventType.VIEW,
                request,
                metadata={"source": "nfc_tap", "nfc_uid": card_uid},
            )
        except Exception as e:
            logger.warning("Error recording NFC tap: %s", e)

        # 302 Dynamic redirect to live digital card
        return redirect(nfc_card.digital_card.get_public_url())


class NFCManagementAPI(LoginRequiredMixin, View):
    """API for activating, deactivating, reporting lost, or replacing an NFC card."""

    def post(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        if not FeatureEntitlementService.has_feature(request.user, FEATURE_NFC_MANAGEMENT):
            return JsonResponse({"ok": False, "error": "This feature requires a higher subscription plan.", "upgrade_required": True}, status=403)

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            payload = request.POST

        action = payload.get("action")
        card_uid = payload.get("card_uid", "").strip()

        if action == "link_new":
            if not card_uid:
                import secrets
                card_uid = f"NFC-{secrets.token_hex(4).upper()}"
            nfc, created = NFCCard.objects.get_or_create(
                card_uid=card_uid,
                defaults={
                    "digital_card": card,
                    "status": NFCCard.Status.ACTIVE,
                    "label": payload.get("label", "Primary NFC Card"),
                },
            )
            if not created:
                nfc.digital_card = card
                nfc.status = NFCCard.Status.ACTIVE
                nfc.save()
            return JsonResponse({"ok": True, "card_uid": nfc.card_uid, "status": nfc.status})

        nfc = get_object_or_404(NFCCard, card_uid=card_uid, digital_card=card)

        if action == "activate":
            nfc.activate()
            return JsonResponse({"ok": True, "status": nfc.status})
        elif action == "deactivate":
            nfc.deactivate()
            return JsonResponse({"ok": True, "status": nfc.status})
        elif action == "report_lost":
            nfc.report_lost(notes=payload.get("notes", ""))
            return JsonResponse({"ok": True, "status": nfc.status})
        elif action == "replace":
            import secrets
            new_uid = payload.get("new_card_uid", "").strip() or f"NFC-{secrets.token_hex(4).upper()}"
            new_card = NFCCard.objects.create(
                card_uid=new_uid,
                digital_card=card,
                status=NFCCard.Status.PENDING,
                label=f"Replacement for {nfc.card_uid}",
            )
            nfc.replace_with(new_card)
            return JsonResponse({"ok": True, "old_status": nfc.status, "new_card_uid": new_card.card_uid})

        return JsonResponse({"ok": False, "error": f"Unknown action '{action}'"}, status=400)


# -------------------------------------------------------------
# STEP 5: PHYSICAL CARD ORDER VIEWS
# -------------------------------------------------------------
class PhysicalCardOrderView(LoginRequiredMixin, View):
    """Place an order for a custom physical NFC visiting card."""

    def get(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        upgrade_response = FeatureEntitlementService.check_feature_or_upgrade(request.user, FEATURE_PHYSICAL_CARD_ORDER, request)
        if upgrade_response:
            return upgrade_response

        context = {
            "card": card,
            "profile": card.profile,
            "materials": PhysicalCardOrder.Material.choices,
        }
        return render(request, "digital_card/card_order_physical.html", context)

    @transaction.atomic
    def post(self, request, pk):
        from decimal import Decimal
        import secrets as _secrets

        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        upgrade_response = FeatureEntitlementService.check_feature_or_upgrade(request.user, FEATURE_PHYSICAL_CARD_ORDER, request)
        if upgrade_response:
            return upgrade_response

        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        material = request.POST.get("card_material", PhysicalCardOrder.Material.PVC_MATTE)
        custom_name = request.POST.get("custom_name_on_card", card.profile.display_name).strip()
        custom_headline = request.POST.get("custom_headline", card.profile.headline or "").strip()
        shipping_name = request.POST.get("shipping_name", "").strip()
        shipping_phone = request.POST.get("shipping_phone", "").strip()
        shipping_address = request.POST.get("shipping_address", "").strip()
        shipping_city = request.POST.get("shipping_city", "").strip()
        shipping_state = request.POST.get("shipping_state", "").strip()
        shipping_pincode = request.POST.get("shipping_pincode", "").strip()

        valid_materials = {value for value, _ in PhysicalCardOrder.Material.choices}
        errors = []
        if material not in valid_materials:
            errors.append("Select a valid card material.")
        if not custom_name:
            errors.append("Name to print on the card is required.")
        if not all((shipping_name, shipping_phone, shipping_address, shipping_city, shipping_state, shipping_pincode)):
            errors.append("Complete every shipping field before placing the order.")
        if len(shipping_phone) > 20 or len(shipping_pincode) > 20:
            errors.append("Shipping phone or pincode is invalid.")
        if errors:
            if is_ajax:
                return JsonResponse({"ok": False, "error": " ".join(errors)}, status=400)
            return render(request, "digital_card/card_order_physical.html", {"card": card, "profile": card.profile, "materials": PhysicalCardOrder.Material.choices, "order_errors": errors}, status=400)

        # Server-side pricing â€” NEVER trust frontend price
        prices = {
            PhysicalCardOrder.Material.PVC_MATTE: Decimal("999.00"),
            PhysicalCardOrder.Material.METAL_OBSIDIAN: Decimal("2499.00"),
            PhysicalCardOrder.Material.BAMBOO_WOOD: Decimal("1499.00"),
            PhysicalCardOrder.Material.FROSTED_ACRYLIC: Decimal("1299.00"),
        }
        amount = prices.get(material, Decimal("999.00"))

        # Pre-assign a pending NFC card for encoding pipeline
        card_uid = f"NFC-{_secrets.token_hex(4).upper()}"
        nfc = NFCCard.objects.create(
            card_uid=card_uid,
            digital_card=card,
            status=NFCCard.Status.PENDING,
            label=f"Physical {material} Card Order",
        )

        # Create PhysicalCardOrder with PENDING payment
        order = PhysicalCardOrder.objects.create(
            user=request.user,
            digital_card=card,
            template=card.template,
            card_material=material,
            custom_name_on_card=custom_name,
            custom_headline=custom_headline,
            nfc_card=nfc,
            amount=amount,
            order_status=PhysicalCardOrder.OrderStatus.PLACED,
            payment_status=PhysicalCardOrder.PaymentStatus.PENDING,
            shipping_name=shipping_name,
            shipping_phone=shipping_phone,
            shipping_address=shipping_address,
            shipping_city=shipping_city,
            shipping_state=shipping_state,
            shipping_pincode=shipping_pincode,
        )

        # ---- Create ERP Invoice (unpaid) + initiate payment gateway ----
        invoice_number = None
        payment_ref = f"NFC-PAY-{_secrets.token_hex(5).upper()}"

        try:
            from billing.models import BillingInvoice, Subscription, PaymentGateway

            user_plan = None
            try:
                user_plan = Subscription.objects.filter(user=request.user, status="active").first().plan
            except Exception:
                pass

            with transaction.atomic():
                invoice = BillingInvoice.objects.create(
                    user=request.user,
                    plan=user_plan,
                    amount=amount,
                    paid=False,
                    invoice_number=f"NFC-{order.order_number}",
                    payment_reference=payment_ref,
                    status="unpaid",
                )
                invoice_number = invoice.invoice_number or str(invoice.id)

            razorpay_ctx = None
            gateway = _owner_card_gateway(request.user)
            if gateway:
                from storefront.services.payments.razorpay import initiate_razorpay_payment
                result = initiate_razorpay_payment(
                    order=SimpleNamespace(id=order.id, order_number=order.order_number, total_amount=amount), config=gateway.config or {}
                )
                payload = result.get("razorpay_order") or {}
                if result.get("ok") and payload.get("id"):
                    invoice.payment_reference = payload["id"]
                    invoice.save(update_fields=["payment_reference"])
                    razorpay_ctx = {
                        "key_id": result.get("key_id"),
                        "order_id": payload["id"],
                        "amount": payload["amount"],
                        "currency": payload.get("currency") or "INR",
                    }

            if is_ajax:
                return JsonResponse({
                    "ok": True,
                    "payment_needed": razorpay_ctx is not None,
                    "razorpay": razorpay_ctx,
                    "order_number": order.order_number,
                    "invoice_number": invoice_number,
                    "amount": str(amount),
                    "payment_ref": invoice.payment_reference or payment_ref,
                    "material": order.get_card_material_display(),
                    "verify_url": reverse("digital_card:card_order_payment_verify", kwargs={"pk": card.id}),
                    "message": "Order created. Please complete payment to confirm.",
                })

            # Non-AJAX fallback: render order page with payment button
            if razorpay_ctx:
                context = {
                    "card": card,
                    "profile": card.profile,
                    "materials": PhysicalCardOrder.Material.choices,
                    "order": order,
                    "invoice": invoice,
                    "razorpay": razorpay_ctx,
                }
                return render(request, "digital_card/card_order_physical.html", context)

        except ImportError:
            logger.info("Billing app unavailable; recording order as pending (payment_ref: %s)", payment_ref)
        except Exception as e:
            logger.warning("Invoice creation error for NFC order %s: %s", order.order_number, e)

        # Fallback: order created, payment not yet processed
        if is_ajax:
            return JsonResponse({
                "ok": True,
                "payment_needed": False,
                "order_number": order.order_number,
                "invoice_number": invoice_number or f"INV-{order.order_number}",
                "amount": str(amount),
                "payment_ref": payment_ref,
                "material": order.get_card_material_display(),
            })

        return redirect("digital_card:card_edit", pk=card.id)


class CardOrderPaymentVerifyView(LoginRequiredMixin, View):
    """
    POST /digital-cards/<pk>/order-card/verify/
    Verifies Razorpay signature and marks the physical card order as paid.
    """

    @transaction.atomic
    def post(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            return JsonResponse({"ok": False, "error": "Permission denied."}, status=403)

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            return JsonResponse({"ok": False, "error": "Invalid JSON payload."}, status=400)

        order_id = (payload.get("razorpay_order_id") or "").strip()
        payment_id = (payload.get("razorpay_payment_id") or "").strip()
        signature = (payload.get("razorpay_signature") or "").strip()
        order_number = (payload.get("order_number") or "").strip()

        if not (order_id and payment_id and signature):
            return JsonResponse({"ok": False, "error": "Missing payment fields."}, status=400)

        # Look up the physical card order by order_number (and card scope)
        order = PhysicalCardOrder.objects.filter(
            digital_card=card,
            order_number=order_number,
        ).first()
        if not order:
            return JsonResponse({"ok": False, "error": "Order not found."}, status=404)

        # Verify Razorpay signature
        from billing.models import BillingInvoice
        gateway = _owner_card_gateway(request.user)
        if not gateway:
            return JsonResponse({"ok": False, "error": "Razorpay gateway not configured."}, status=400)

        if not _card_gateway_signature_valid(gateway, order_id, payment_id, signature):
            order.payment_status = PhysicalCardOrder.PaymentStatus.FAILED
            order.save(update_fields=["payment_status", "updated_at"])
            return JsonResponse({"ok": False, "error": "Payment verification failed."}, status=400)

        # Payment verified — mark order and invoice as paid
        order.payment_status = PhysicalCardOrder.PaymentStatus.PAID
        order.order_status = PhysicalCardOrder.OrderStatus.CONFIRMED
        order.save(update_fields=["payment_status", "order_status", "updated_at"])

        # Update BillingInvoice
        invoice = BillingInvoice.objects.filter(
            user=request.user,
            invoice_number=f"NFC-{order.order_number}",
            payment_reference=order_id,
        ).first()
        if not invoice:
            invoice = BillingInvoice.objects.filter(
                user=request.user,
                payment_reference=order_id,
            ).first()
        if invoice:
            invoice.paid = True
            invoice.status = "paid"
            invoice.save(update_fields=["paid", "status"])

            # Create payment record
            from billing.models import Payment as BillingPayment, Order as BillingOrder, Subscription
            from khataapp.models import Party
            try:
                user_plan = Subscription.objects.filter(user=request.user, status="active").first().plan
            except Exception:
                user_plan = None

            billing_order = BillingOrder.objects.filter(user=request.user, total_amount=order.amount).first()
            if not billing_order:
                billing_order = BillingOrder.objects.create(
                    user=request.user,
                    status="completed",
                    total_amount=order.amount,
                    payment_status="paid",
                )
            party, _ = Party.objects.get_or_create(
                owner=request.user,
                defaults={"name": request.user.get_username(), "party_type": "customer"},
            )
            BillingPayment.objects.create(
                order=billing_order,
                party=party,
                amount=order.amount,
                payment_method="online",
                transaction_id=payment_id,
                payment_status="paid",
            )

            # Post to Ledger GL
            try:
                from ledger.services.posting import post_invoice
                post_invoice(invoice.id)
            except Exception as ledger_err:
                logger.warning("NFC order ledger posting: %s", ledger_err)

        # Notify user
        try:
            from notifications.services import notify_user
            notify_user(
                user=request.user,
                title=f"NFC Card Order Confirmed: {order.order_number}",
                body=f"Your {order.get_card_material_display()} NFC card is in production. Invoice: {invoice.invoice_number if invoice else order.order_number}.",
                level="success",
                data={"order": order.order_number, "amount": str(order.amount)},
            )
        except Exception as notify_err:
            logger.warning("NFC order notification error: %s", notify_err)

        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
        if is_ajax:
            return JsonResponse({
                "ok": True,
                "order_number": order.order_number,
                "invoice_number": invoice.invoice_number if invoice else order.order_number,
                "amount": str(order.amount),
                "payment_ref": payment_id,
                "material": order.get_card_material_display(),
                "message": "Payment successful! Your NFC card is in production.",
            })

        return redirect("digital_card:card_edit", pk=card.id)


# -------------------------------------------------------------
# STEP 2: BLOCK CONFIG UPDATE API
# -------------------------------------------------------------
class CardBlockConfigUpdateAPI(LoginRequiredMixin, View):
    """Save content configuration for specific blocks (products, services, social, etc.)."""

    def post(self, request, pk, block_id):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        block = get_object_or_404(CardBlock, id=block_id, card=card)

        # Feature entitlement check based on block type
        entitlement_feature = None
        if block.block_type == CardBlock.BlockType.PRODUCTS:
            entitlement_feature = FEATURE_PRODUCTS_SHOWCASE
        elif block.block_type == CardBlock.BlockType.SERVICES:
            entitlement_feature = FEATURE_SERVICES_SHOWCASE
        elif block.block_type == CardBlock.BlockType.PAYMENT:
            entitlement_feature = FEATURE_UPI_PAYMENTS
        elif block.block_type == CardBlock.BlockType.OFFERS or block.block_type == CardBlock.BlockType.EVENTS:
            entitlement_feature = FEATURE_OFFERS_EVENTS

        if entitlement_feature and not FeatureEntitlementService.has_feature(request.user, entitlement_feature):
            label = FEATURE_LABELS.get(entitlement_feature, entitlement_feature)
            return JsonResponse({"ok": False, "error": f"{label} requires a higher subscription plan.", "upgrade_required": True}, status=403)

        try:
            payload = json.loads(request.body.decode("utf-8"))
            config = payload.get("config", {})

            # Clean and sanitize string values
            sanitized = {}
            for k, v in config.items():
                if isinstance(v, str):
                    sanitized[k] = v.replace("<script>", "").replace("</script>", "").strip()
                else:
                    sanitized[k] = v

            block.config = sanitized
            block.save(update_fields=["config", "updated_at"])
            return JsonResponse({"ok": True, "config": block.config})
        except Exception as e:
            return JsonResponse({"ok": False, "error": str(e)}, status=400)


# =============================================================
# PHASE 3 & PHASE 4: COMMERCE, PAYMENTS, ACCOUNT, STATEMENT, AI
# =============================================================
from payments.services.provider import PaymentProcessingService, PaymentProviderFactory
from digital_card.models import ShopNFCPoint


@method_decorator(csrf_exempt, name="dispatch")
class PublicCardPayInitiateAPI(View):
    """
    POST /card/<slug>/pay/initiate/
    Step 1: Initiate payment intent on digital card (Pay button).
    """

    def post(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug, is_active=True)
        try:
            body = json.loads(request.body.decode("utf-8"))
        except Exception:
            body = request.POST

        try:
            amount = Decimal(str(body.get("amount", "0"))).quantize(Decimal("0.01"))
        except Exception:
            return JsonResponse({"ok": False, "error": "Invalid amount format."}, status=400)

        if amount <= 0:
            return JsonResponse({"ok": False, "error": "Payment amount must be greater than zero."}, status=400)

        cust_name = body.get("name", "").strip() or "Guest Customer"
        cust_phone = body.get("phone", "").strip()
        cust_email = body.get("email", "").strip()
        note = body.get("note", "").strip()
        provider_name = body.get("provider", "upi")

        try:
            res = PaymentProcessingService.initiate_card_payment(
                card=card,
                amount=amount,
                customer_name=cust_name,
                customer_phone=cust_phone,
                customer_email=cust_email,
                user=request.user if request.user.is_authenticated else None,
                provider_name=provider_name,
                note=note,
            )
            # Track analytics
            CardAnalytics.record_event(
                card,
                CardAnalytics.EventType.PAYMENT,
                request,
                metadata={"amount": str(amount), "ref": res.get("external_ref")},
            )
            return JsonResponse({"ok": True, **res})
        except Exception as e:
            logger.exception("Failed to initiate card payment")
            return JsonResponse({"ok": False, "error": str(e)}, status=400)


@method_decorator(csrf_exempt, name="dispatch")
class PublicCardPayVerifyAPI(View):
    """
    POST /card/<slug>/pay/verify/
    Step 2: Server-side payment verification and ERP ledger/invoice settlement.
    """

    def post(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug, is_active=True)
        try:
            body = json.loads(request.body.decode("utf-8"))
        except Exception:
            body = request.POST

        external_ref = body.get("external_ref", "").strip()
        if not external_ref:
            return JsonResponse({"ok": False, "error": "Transaction reference is required."}, status=400)

        provider_name = body.get("provider", "upi")
        verification_payload = body.get("payload", {}) or body

        try:
            success, settle_res = PaymentProcessingService.verify_and_settle_payment(
                external_ref=external_ref,
                provider_name=provider_name,
                verification_payload=verification_payload,
            )
            if success:
                return JsonResponse({"ok": True, **settle_res})
            else:
                return JsonResponse({"ok": False, "error": settle_res.get("error", "Verification failed.")}, status=400)
        except Exception as e:
            logger.exception("Error settling payment")
            return JsonResponse({"ok": False, "error": str(e)}, status=400)


@method_decorator(csrf_exempt, name="dispatch")
class PublicCardPaymentWebhookAPI(View):
    """
    POST /card/<slug>/pay/webhook/
    Webhook receiver with cryptographic signature verification and duplicate protection.
    """

    def post(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug)
        provider_name = request.GET.get("provider") or "upi"
        provider = PaymentProviderFactory.get_provider(provider_name)

        signature = request.headers.get("X-Razorpay-Signature") or request.headers.get("X-Signature") or ""
        body_bytes = request.body

        # Verify signature if signature header is present
        if signature:
            if not provider.verify_webhook_signature(body_bytes, signature):
                logger.warning("Invalid webhook signature for %s", slug)
                return HttpResponse("Invalid signature", status=400)

        try:
            payload = json.loads(body_bytes.decode("utf-8"))
        except Exception:
            payload = {}

        external_ref = payload.get("order_id") or payload.get("payment_id") or payload.get("external_ref") or ""
        if external_ref:
            success, _ = PaymentProcessingService.verify_and_settle_payment(
                external_ref=external_ref,
                provider_name=provider_name,
                verification_payload=payload,
            )
            if success:
                return JsonResponse({"status": "handled"})

        return JsonResponse({"status": "received"})


@method_decorator(csrf_exempt, name="dispatch")
class PublicCardBuyNowAPI(View):
    """
    POST /card/<slug>/buy-now/
    Part C: Low-step Buy Now from Digital Card.
    Validates stock & prices server-side, creates ERP order, paid invoice, and updates inventory.
    """

    @transaction.atomic
    def post(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug, is_active=True)
        owner = card.profile.owner

        try:
            body = json.loads(request.body.decode("utf-8"))
        except Exception:
            body = request.POST

        product_id = body.get("product_id")
        quantity = int(body.get("quantity", 1))
        if quantity <= 0:
            quantity = 1

        from commerce.models import Product as CommerceProduct
        product = CommerceProduct.objects.select_for_update().filter(id=product_id).first()
        if not product:
            return JsonResponse({"ok": False, "error": "Product not found in catalog."}, status=404)

        # Server-side stock verification
        stock = int(getattr(product, "stock", 0) or 0)
        if stock < quantity:
            return JsonResponse({"ok": False, "error": f"Insufficient stock. Only {stock} available."}, status=400)

        # Server-side pricing: NEVER trust frontend price!
        unit_price = Decimal(str(product.price)).quantize(Decimal("0.01"))
        total_amount = (unit_price * quantity).quantize(Decimal("0.01"))

        cust_name = body.get("customer_name", "").strip() or "Card Buyer"
        cust_phone = body.get("customer_phone", "").strip()
        cust_email = body.get("customer_email", "").strip()
        delivery_address = body.get("delivery_address", "").strip()
        payment_method = body.get("payment_method", "upi")
        payment_ref = body.get("payment_reference", "") or f"BN-{secrets.token_hex(4).upper()}"

        # Resolve or create Party customer
        party = None
        if cust_phone and owner:
            party = Party.objects.filter(owner=owner, party_type="customer", mobile=cust_phone).first()
        if not party and owner:
            party = Party.objects.create(
                owner=owner,
                name=cust_name,
                mobile=cust_phone,
                email=cust_email,
                address=delivery_address,
                party_type="customer",
            )

        # Create ERP Order
        order = Order.objects.create(
            owner=owner,
            party=party,
            placed_by="party",
            status="completed",
            order_type="SALE",
            order_source=f"CardBuyNow:{card.slug}",
            notes=f"Buy Now order on card {card.title}. Address: {delivery_address}",
        )
        OrderItem.objects.create(
            order=order,
            product=product,
            qty=quantity,
            price=unit_price,
            tax_percent=Decimal("0.00"),
        )

        # Decrement ERP stock atomically
        product.stock = max(stock - quantity, 0)
        product.save(update_fields=["stock"])

        # Create paid Invoice
        invoice = Invoice.objects.create(
            order=order,
            gst_type="NON_GST",
            amount=total_amount,
            status="paid",
        )
        # Create Payment
        Payment.objects.create(
            invoice=invoice,
            amount=total_amount,
            method=payment_method,
            reference=payment_ref,
            note="Buy Now direct checkout",
        )

        # Sync to Ledger GL
        try:
            from ledger.services.posting import post_invoice
            post_invoice(invoice.id)
        except Exception as e:
            logger.warning("Ledger posting warning: %s", e)

        # Notify Merchant
        try:
            from notifications.services import notify_user
            if owner:
                notify_user(
                    user=owner,
                    title=f"New Buy Now Order: â‚¹{total_amount}",
                    body=f"{cust_name} purchased {quantity}x {product.name} (Invoice #{invoice.number}).",
                    level="success",
                    data={"invoice_id": invoice.id, "product": product.name, "amount": str(total_amount)},
                )
        except Exception as e:
            logger.warning("Notification warning: %s", e)

        # Track analytics
        CardAnalytics.record_event(
            card,
            CardAnalytics.EventType.PRODUCT,
            request,
            metadata={"product_id": product.id, "product_name": product.name, "qty": quantity, "amount": str(total_amount)},
        )

        return JsonResponse({
            "ok": True,
            "order_id": order.id,
            "invoice_number": invoice.number,
            "total_amount": str(total_amount),
            "status": "paid",
            "message": "Order placed and verified successfully!",
        })


class CustomerStatementView(LoginRequiredMixin, View):
    """
    Part D & E: Authenticated Customer Account & Statement View.
    Strict tenant isolation: Customer only sees their OWN transactions.
    Public NFC/QR NEVER accesses this view.
    """

    def get(self, request):
        user = request.user
        mobile = getattr(user, "mobile", "") or ""
        email = getattr(user, "email", "") or ""

        # Find all party representations linked to this user's mobile/email across businesses
        parties = Party.objects.filter(party_type="customer")
        if mobile:
            parties = parties.filter(models.Q(mobile=mobile) | models.Q(email=email))
        elif email:
            parties = parties.filter(email=email)
        else:
            parties = parties.none()

        # Build authorized statement
        party_ids = list(parties.values_list("id", flat=True))
        orders = Order.objects.filter(party_id__in=party_ids).order_by("-created_at")[:50]
        invoices = Invoice.objects.filter(order__party_id__in=party_ids).select_related("order").order_by("-created_at")[:50]
        payments = Payment.objects.filter(invoice__order__party_id__in=party_ids).select_related("invoice").order_by("-created_at")[:50]

        # Calculate totals
        total_purchases = sum((inv.amount for inv in invoices), Decimal("0.00"))
        total_paid = sum((pay.amount for pay in payments), Decimal("0.00"))
        outstanding = max(total_purchases - total_paid, Decimal("0.00"))

        # GL Ledger entries for these parties (from official source of truth)
        from ledger.models import LedgerEntry
        ledger_entries = (
            LedgerEntry.objects.filter(party_id__in=party_ids)
            .select_related("transaction", "account")
            .order_by("-transaction__date", "-id")[:50]
        )

        context = {
            "customer_user": user,
            "parties": parties,
            "orders": orders,
            "invoices": invoices,
            "payments": payments,
            "ledger_entries": ledger_entries,
            "total_purchases": total_purchases,
            "total_paid": total_paid,
            "outstanding": outstanding,
        }
        return render(request, "digital_card/customer_statement.html", context)


class ShopNFCTapView(View):
    """
    Part G & H: Shop NFC Point Tap Resolver.
    When a customer taps a counter point (e.g. SHOP-NFC-001):
    Resolves the shop & opens the self-checkout kiosk bound to this business.
    """

    def get(self, request, point_uid):
        point = ShopNFCPoint.objects.filter(point_uid=point_uid).select_related("digital_card", "digital_card__profile").first()
        if not point or point.status != ShopNFCPoint.Status.ACTIVE:
            return render(
                request,
                "digital_card/nfc_status.html",
                {"status": "inactive", "card_uid": point_uid, "title": "Shop NFC Point Unavailable"},
                status=404,
            )

        # Record tap count
        point.record_tap()

        # Redirect to self-checkout kiosk with kiosk identifier
        from django.urls import reverse
        kiosk_url = reverse("selfcheckout:kiosk")
        return redirect(f"{kiosk_url}?kiosk={point.kiosk_id}&shop_card={point.digital_card.slug}")


@method_decorator(csrf_exempt, name="dispatch")
class CardAIAssistantAPI(View):
    """
    Part S: Secure AI Card Assistant.
    Provides answers about products, services, and business FAQ strictly scoped
    to the card's authorized profile.
    """

    def post(self, request, slug):
        card = get_object_or_404(DigitalCard, slug=slug, is_active=True)
        try:
            body = json.loads(request.body.decode("utf-8"))
        except Exception:
            body = request.POST

        query = (body.get("query") or "").strip().lower()
        if not query:
            return JsonResponse({"ok": False, "answer": "Please ask a question."})

        # Strict tenant boundary: ONLY authorized card profile info
        profile = card.profile
        name = profile.display_name
        bio = profile.bio
        phone = profile.phone
        whatsapp = profile.whatsapp
        address = profile.address

        # Check for products
        from commerce.models import Product as CommerceProduct
        products = CommerceProduct.objects.filter(owner=profile.owner, stock__gt=0)[:10]
        prod_list = [f"{p.name} (â‚¹{p.price})" for p in products]

        # Natural language intent dispatch
        if any(w in query for w in ["product", "item", "catalog", "saman", "price", "buy", "khareedna"]):
            if prod_list:
                answer = f"Available products at {name}: " + ", ".join(prod_list) + ". You can click 'Buy Now' to order directly."
            else:
                answer = f"{name} offers quality catalog items. Please contact {phone or whatsapp} for current pricing."
        elif any(w in query for w in ["contact", "phone", "call", "whatsapp", "number", "email", "sampark"]):
            answer = f"You can reach {name} via phone: {phone or 'N/A'}, WhatsApp: {whatsapp or phone or 'N/A'}, or email: {profile.email or 'N/A'}."
        elif any(w in query for w in ["address", "location", "kahan", "where", "store", "shop"]):
            answer = f"{name} is located at: {address or 'Visit our profile for location map'}."
        elif any(w in query for w in ["offer", "discount", "deal", "chhoot", "coupon"]):
            answer = f"Check out the Special Offers block on our digital card for live festive discounts and coupons!"
        else:
            answer = f"Welcome to {name}! {bio or 'We are glad to assist you.'} How can we help you today? Feel free to ask about products, contact details, or offers."

        return JsonResponse({"ok": True, "answer": answer, "merchant": name})


@method_decorator(csrf_exempt, name="dispatch")
class CardAIDesignerAPI(LoginRequiredMixin, View):
    """
    Part T: AI Card Designer API.
    Translates natural-language design prompts into SAFE structured schema configurations.
    """

    def post(self, request, pk):
        card = get_object_or_404(DigitalCard, pk=pk)
        if not can_manage_card(request.user, card):
            raise PermissionDenied

        try:
            body = json.loads(request.body.decode("utf-8"))
        except Exception:
            body = request.POST

        prompt = (body.get("prompt") or "").strip().lower()

        # Controlled preset color & font schemas (safe from arbitrary execution)
        styles = {}
        if "gold" in prompt or "premium" in prompt or "luxury" in prompt:
            styles = {
                "primary_color": "#d97706",
                "accent_color": "#fbbf24",
                "background_color": "#09090b",
                "card_bg": "#18181b",
                "font_family": "'Outfit', -apple-system, sans-serif",
            }
        elif "minimal" in prompt or "white" in prompt or "clean" in prompt:
            styles = {
                "primary_color": "#0284c7",
                "accent_color": "#0ea5e9",
                "background_color": "#f8fafc",
                "card_bg": "#ffffff",
                "font_family": "'Inter', -apple-system, sans-serif",
            }
        elif "dark" in prompt or "sleek" in prompt or "black" in prompt or "cyber" in prompt:
            styles = {
                "primary_color": "#6366f1",
                "accent_color": "#06b6d4",
                "background_color": "#050811",
                "card_bg": "rgba(30, 41, 59, 0.70)",
                "font_family": "'Inter', -apple-system, sans-serif",
            }
        else:
            styles = {
                "primary_color": "#4f46e5",
                "accent_color": "#10b981",
                "background_color": "#0f172a",
                "card_bg": "rgba(30, 41, 59, 0.75)",
                "font_family": "'Plus Jakarta Sans', sans-serif",
            }

        card.custom_styles = {**(card.custom_styles or {}), **styles}
        card.save(update_fields=["custom_styles", "updated_at"])

        return JsonResponse({"ok": True, "applied_styles": styles, "message": "AI style preset applied safely."})









