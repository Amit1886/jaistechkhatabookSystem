from __future__ import annotations

import json
import logging
import requests
import secrets
import time
import uuid

logger = logging.getLogger(__name__)

_QR_INIT_COOLDOWN: dict[str, float] = {}

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from whatsapp.models import WhatsAppAccount, WhatsAppMessage, WhatsAppOperator, WhatsAppSession
from whatsapp.services.friendly_errors import friendly_error
from whatsapp.services.phone import normalize_wa_phone
from whatsapp.services.gateway_autostart import restart_local_gateway


def _default_gateway_base_url() -> str:
    url = str(getattr(settings, "WA_GATEWAY_BASE_URL", "") or getattr(settings, "WHATSAPP_GATEWAY_BASE_URL", "") or "").strip().rstrip("/")
    if "ultramsg.com" in url.lower():
        return ""
    return url or "http://127.0.0.1:3100"


def _default_gateway_api_key() -> str:
    return str(getattr(settings, "WA_GATEWAY_API_KEY", "") or getattr(settings, "WHATSAPP_GATEWAY_API_KEY", "") or "")


def _default_country_code() -> str:
    return str(getattr(settings, "WA_DEFAULT_COUNTRY_CODE", "") or "")


def is_gateway_available(base_url: str = "") -> bool:
    """Fast, non-blocking check whether the local WhatsApp gateway is running."""
    from whatsapp.services.gateway_autostart import _is_port_open, _parse_host_port

    url = (base_url or _default_gateway_base_url()).strip()
    host, port = _parse_host_port(url)
    return _is_port_open(host, port, timeout=0.35)


def _seed_demo_products(*, owner) -> None:
    """
    Seed a minimal demo catalog so 'products' works immediately for new users.
    Safe: only seeds when the owner has zero products.
    """
    try:
        from decimal import Decimal

        from commerce.models import Category, Product

        if Product.objects.filter(owner=owner).exists():
            return

        grocery = Category.objects.create(owner=owner, name="Grocery", description="Demo category")
        dairy = Category.objects.create(owner=owner, name="Dairy", description="Demo category")

        def _sku() -> str:
            return ("DEMO-" + secrets.token_hex(5)).upper()

        Product.objects.bulk_create(
            [
                Product(owner=owner, category=grocery, name="Rice", price=Decimal("55.00"), stock=120, min_stock=10, sku=_sku(), unit="kg"),
                Product(owner=owner, category=grocery, name="Sugar", price=Decimal("45.00"), stock=80, min_stock=10, sku=_sku(), unit="kg"),
                Product(owner=owner, category=grocery, name="Wheat Flour", price=Decimal("42.00"), stock=70, min_stock=10, sku=_sku(), unit="kg"),
                Product(owner=owner, category=dairy, name="Milk", price=Decimal("30.00"), stock=50, min_stock=10, sku=_sku(), unit="ltr"),
            ]
        )
    except Exception:
        # Demo seeding should never break setup.
        return


def _ensure_operator_for_user(*, owner, account: WhatsAppAccount) -> None:
    """
    Allow the logged-in user mobile (or provided WhatsApp number) to run admin/report commands via WhatsApp.
    """
    try:
        raw = str(getattr(owner, "mobile", "") or "").strip() or (account.phone_number or "")
        phone = normalize_wa_phone(raw, default_country_code=_default_country_code())
        if not phone:
            return
        WhatsAppOperator.objects.get_or_create(
            owner=owner,
            whatsapp_account=account,
            phone_number=phone,
            defaults={"display_name": (getattr(owner, "username", "") or getattr(owner, "email", "") or "")[:120], "role": WhatsAppOperator.Role.ADMIN},
        )
    except Exception:
        return


def _request_qr_and_store_session(*, account: WhatsAppAccount) -> tuple[bool, str, bool]:
    """
    Requests QR from gateway service and updates WhatsAppSession and WhatsAppAccount.
    Returns (ok, payload, is_connected)
    """
    from whatsapp.services.provider_clients import get_outbound_client

    if not is_gateway_available(account.gateway_base_url):
        err = "gateway_unreachable"
        sess = WhatsAppSession.objects.filter(account=account).order_by("-updated_at").first()
        if not sess:
            sess = WhatsAppSession.objects.create(account=account)
        sess.status = WhatsAppSession.Status.DISCONNECTED
        sess.qr_payload = ""
        sess.last_error = friendly_error(err)
        sess.save(update_fields=["status", "qr_payload", "last_error", "updated_at"])
        account.status = WhatsAppAccount.Status.DISCONNECTED
        account.save(update_fields=["status", "updated_at"])
        return False, err, False

    client = get_outbound_client(account)

    # Cooldown & deduplication guard: prevent rapid duplicate starts on the gateway
    account_key = str(account.id)
    last_req_ts = _QR_INIT_COOLDOWN.get(account_key, 0.0)
    now_ts = time.time()
    if (now_ts - last_req_ts) < 4.0:
        st_res = client.get_status()
        if st_res.ok:
            try:
                st_data = json.loads(st_res.response_text or "{}")
            except Exception:
                st_data = {}
            qr_candidate = str(st_data.get("qr_image") or "")
            if not qr_candidate and str(st_data.get("qr") or "").startswith("data:image"):
                qr_candidate = str(st_data.get("qr"))
            is_conn = bool(st_data.get("is_ready") or st_data.get("is_logged_in")) or (
                str(st_data.get("status") or "").strip().lower() in ("ready", "inchat", "islogged")
            )
            # Only return early if we actually have something useful:
            # a valid QR image or a confirmed connected session.
            # If disconnected with no QR, fall through to request a fresh one.
            if is_conn or bool(qr_candidate):
                return bool(st_res.ok and (is_conn or bool(qr_candidate))), qr_candidate or st_data.get("status", ""), is_conn
            # Disconnected/no-QR: drop through to issue a fresh request_qr()
            logger.info(
                "Gateway session for account %s is %s with no QR; bypassing cooldown to request fresh QR.",
                account.id, st_data.get("status", "unknown")
            )

    _QR_INIT_COOLDOWN[account_key] = now_ts

    # IMPORTANT: Always check LIVE gateway status before doing anything that could destroy auth.
    # The Django DB may show 'disconnected' while the gateway is already inChat (auto-reconnected).
    # Calling reconnect(destroy_auth=True) against a live session would destroy valid auth — never do this here.
    # Only POST /session/logout with destroy_auth should be done from the explicit 'disconnect' action.
    #
    # Strategy:
    # 1. Read live /sessions/status from gateway (fast, read-only).
    # 2. If gateway is already connected → sync DB, return connected, no QR needed.
    # 3. If gateway has a pending QR → return it.
    # 4. Otherwise → call request_qr() with 60s timeout to give WPPConnect more time.
    live_status_res = client.get_status()
    if live_status_res.ok:
        try:
            live_data = json.loads(live_status_res.response_text or "{}")
        except Exception:
            live_data = {}
        live_is_conn = bool(live_data.get("is_ready") or live_data.get("is_logged_in")) or (
            str(live_data.get("status") or "").strip().lower() in ("ready", "inchat", "islogged")
        )
        live_qr = str(live_data.get("qr_image") or "")
        if not live_qr and str(live_data.get("qr") or "").startswith("data:image"):
            live_qr = str(live_data.get("qr"))

        if live_is_conn:
            # Gateway is already connected — DB was stale. Sync and return connected.
            logger.info(
                "Gateway session for account %s is already connected (live status=%s); syncing DB.",
                account.id, live_data.get("status"),
            )
            sess = WhatsAppSession.objects.filter(account=account).order_by("-updated_at").first()
            if not sess:
                sess = WhatsAppSession.objects.create(account=account)
            sess.status = WhatsAppSession.Status.CONNECTED
            sess.qr_payload = ""
            sess.last_connected_at = timezone.now()
            sess.last_error = ""
            account.status = WhatsAppAccount.Status.CONNECTED
            sess.save(update_fields=["status", "qr_payload", "last_qr_at", "last_connected_at", "last_error", "updated_at"])
            account.save(update_fields=["status", "updated_at"])
            return True, "connected", True

        if live_qr:
            # Gateway already has a QR pending — return it directly, no new request needed.
            logger.info(
                "Gateway session for account %s already has a pending QR; returning it.",
                account.id,
            )
            sess = WhatsAppSession.objects.filter(account=account).order_by("-updated_at").first()
            if not sess:
                sess = WhatsAppSession.objects.create(account=account)
            sess.status = WhatsAppSession.Status.QR_REQUIRED
            sess.qr_payload = live_qr
            sess.last_qr_at = timezone.now()
            sess.last_error = ""
            account.status = WhatsAppAccount.Status.CONNECTING
            sess.save(update_fields=["status", "qr_payload", "last_qr_at", "last_connected_at", "last_error", "updated_at"])
            account.save(update_fields=["status", "updated_at"])
            return True, live_qr, False

    # Gateway session is genuinely disconnected/new and has no QR — start a fresh one.
    # Use 60s timeout to give WPPConnect enough time to launch browser and emit a QR.
    res = client.request_qr(timeout_ms=60000)


    payload = (res.response_text or "").strip()
    parsed_qr = ""
    try:
        j = json.loads(payload)
        if isinstance(j, dict) and str(j.get("qr") or "").startswith("data:image"):
            parsed_qr = str(j.get("qr"))
    except Exception:
        pass

    if payload.startswith("data:image"):
        parsed_qr = payload

    raw_connected = bool(res.ok) and (payload.lower() == "connected" or payload.lower() == "ready")
    is_connected = False
    if raw_connected:
        # Task 5: Do not mark a session connected merely because /sessions/qr returns "connected".
        # Verify actual login state via the read-only status endpoint.
        st_check = client.get_status()
        if st_check.ok:
            try:
                st_data = json.loads(st_check.response_text or "{}")
            except Exception:
                st_data = {}
            is_connected = bool(st_data.get("is_ready") or st_data.get("is_logged_in")) or (
                str(st_data.get("status") or "").strip().lower() in ("ready", "inchat", "islogged")
            )
            if not is_connected:
                logger.warning(
                    "Gateway returned 'connected' from /sessions/qr for account %s, but /sessions/status reports unready (status=%s, is_ready=%s)",
                    account.id,
                    st_data.get("status"),
                    st_data.get("is_ready"),
                )

    sess = WhatsAppSession.objects.filter(account=account).order_by("-updated_at").first()
    if not sess:
        sess = WhatsAppSession.objects.create(account=account)

    if is_connected:
        sess.status = WhatsAppSession.Status.CONNECTED
        sess.qr_payload = ""
        sess.last_connected_at = timezone.now()
        sess.last_error = ""
        account.status = WhatsAppAccount.Status.CONNECTED
    elif res.ok and parsed_qr:
        sess.status = WhatsAppSession.Status.QR_REQUIRED
        sess.qr_payload = parsed_qr
        sess.last_qr_at = timezone.now()
        sess.last_error = ""
        account.status = WhatsAppAccount.Status.CONNECTING
    elif raw_connected and not is_connected:
        # Inconsistent result: /sessions/qr claimed connected, but /sessions/status is not ready
        sess.status = WhatsAppSession.Status.NEW
        sess.qr_payload = ""
        sess.last_error = "Gateway reported session initialized; waiting for login verification."
        account.status = WhatsAppAccount.Status.CONNECTING
    else:
        is_unreach = res.status_code == 503 or "gateway_unreachable" in payload
        sess.status = WhatsAppSession.Status.DISCONNECTED if is_unreach else WhatsAppSession.Status.ERROR
        sess.qr_payload = ""
        sess.last_error = friendly_error(payload or "qr_failed")[:2000]
        account.status = WhatsAppAccount.Status.DISCONNECTED if is_unreach else WhatsAppAccount.Status.ERROR

    sess.save(update_fields=["status", "qr_payload", "last_qr_at", "last_connected_at", "last_error", "updated_at"])
    account.save(update_fields=["status", "updated_at"])
    return bool(res.ok and (is_connected or bool(parsed_qr))), payload, is_connected


@login_required
def whatsapp_setup_wizard(request):
    """
    Smart step-by-step setup for user WhatsApp connection.

    Supports:
    - WhatsApp Cloud API (Official) token setup
    - Web Gateway (QR) setup (gateway service generates QR)
    """
    accounts = list(WhatsAppAccount.objects.filter(owner=request.user).order_by("-updated_at", "-created_at")[:50])
    selected = None
    selected_id = (request.GET.get("account") or "").strip()
    if selected_id:
        selected = get_object_or_404(WhatsAppAccount, id=selected_id, owner=request.user)
    elif accounts:
        selected = accounts[0]

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action == "start_local_gateway":
            try:
                started = restart_local_gateway()
                if started:
                    messages.success(request, "Local gateway start triggered. Refresh QR in a moment.")
                else:
                    messages.info(request, "Gateway not started. Ensure Node + whatsapp_gateway are installed.")
            except Exception:
                messages.error(request, "Could not start local gateway.")
            return redirect(reverse("whatsapp:setup_wizard") + "?mode=personal" + (f"&account={selected.id}" if selected else ""))

        if action == "check_gateway":
            base_url = (selected.gateway_base_url if selected else "") or _default_gateway_base_url()
            online = is_gateway_available(base_url)
            if online:
                messages.success(request, f"WhatsApp gateway is reachable at {base_url}.")
            else:
                messages.warning(request, f"Gateway offline: Could not connect to {base_url}. Start the gateway service or switch to Business API.")
            return redirect(reverse("whatsapp:setup_wizard") + "?mode=personal" + (f"&account={selected.id}" if selected else ""))

        if action == "quick_demo_setup":
            raw_phone = (request.POST.get("quick_phone_number") or "").strip()[:32]
            if not raw_phone:
                raw_phone = getattr(request.user, "mobile", "") or "9555733478"
            phone_number = normalize_wa_phone(raw_phone, default_country_code=_default_country_code())
            if not phone_number:
                messages.error(request, "WhatsApp number is required.")
                return redirect(reverse("whatsapp:setup_wizard") + "?mode=personal")

            gateway_base_url = (_default_gateway_base_url() or "").strip()[:255]
            gateway_api_key = (_default_gateway_api_key() or "").strip()

            with transaction.atomic():
                d10 = phone_number[-10:] if len(phone_number) > 10 else phone_number
                acc = WhatsAppAccount.objects.filter(
                    owner=request.user,
                    provider=WhatsAppAccount.Provider.WEB_GATEWAY,
                    phone_number=phone_number,
                ).first()
                if not acc and d10:
                    acc = (
                        WhatsAppAccount.objects.filter(
                            owner=request.user,
                            provider=WhatsAppAccount.Provider.WEB_GATEWAY,
                            phone_number__endswith=d10,
                        )
                        .order_by("-updated_at", "-created_at")
                        .first()
                    )
                if not acc:
                    acc = WhatsAppAccount.objects.create(
                        owner=request.user,
                        label="WhatsApp (Demo)",
                        phone_number=phone_number,
                        provider=WhatsAppAccount.Provider.WEB_GATEWAY,
                        status=WhatsAppAccount.Status.DISCONNECTED,
                        gateway_base_url=gateway_base_url,
                        gateway_session_id=uuid.uuid4().hex,
                    )
                if gateway_base_url:
                    acc.gateway_base_url = gateway_base_url
                if gateway_api_key:
                    acc.gateway_api_key = gateway_api_key
                elif _default_gateway_api_key():
                    acc.gateway_api_key = _default_gateway_api_key()
                if not (acc.gateway_session_id or "").strip():
                    acc.gateway_session_id = uuid.uuid4().hex
                if phone_number and (acc.phone_number or "").strip() != phone_number:
                    conflict = (
                        WhatsAppAccount.objects.filter(owner=request.user, phone_number=phone_number)
                        .exclude(id=acc.id)
                        .exists()
                    )
                    if not conflict:
                        acc.phone_number = phone_number
                if not (acc.label or "").strip():
                    acc.label = "WhatsApp (Demo)"
                acc.save()

                _seed_demo_products(owner=request.user)
                _ensure_operator_for_user(owner=request.user, account=acc)

                try:
                    from whatsapp.visual_views import _create_demo_flow

                    _create_demo_flow(owner=request.user, account=acc)
                except Exception:
                    pass

                ok, payload, is_connected = _request_qr_and_store_session(account=acc)

            if ok and is_connected:
                messages.success(request, "WhatsApp is connected and ready.")
            elif ok:
                messages.success(request, "Demo setup ready. Scan the QR code to connect.")
            else:
                messages.warning(
                    request,
                    f"Demo created, but gateway is offline or QR request failed: {friendly_error(payload or 'gateway_unreachable')[:220]}. "
                    "Start the local gateway or use WhatsApp Business API."
                )
            return redirect(reverse("whatsapp:setup_wizard") + f"?mode=personal&account={acc.id}")

        if action == "disconnect" and selected:
            try:
                if selected.provider == WhatsAppAccount.Provider.WEB_GATEWAY:
                    from whatsapp.services.provider_clients import get_outbound_client

                    client = get_outbound_client(selected)
                    if hasattr(client, "disconnect"):
                        client.disconnect(destroy_auth=True)
                selected.status = WhatsAppAccount.Status.DISCONNECTED
                selected.is_active_provider = False
                selected.save(update_fields=["status", "is_active_provider", "updated_at"])
                sess = WhatsAppSession.objects.filter(account=selected).first()
                if sess:
                    sess.status = WhatsAppSession.Status.DISCONNECTED
                    sess.qr_payload = ""
                    sess.save(update_fields=["status", "qr_payload", "updated_at"])
                messages.success(request, "Personal WhatsApp session disconnected.")
            except Exception:
                messages.error(request, "Failed to disconnect.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?mode=personal&account={selected.id}")

        if action == "connect_meta_api":
            pid = (request.POST.get("meta_phone_number_id") or "").strip()[:64]
            token = (request.POST.get("meta_access_token") or "").strip()
            version = (request.POST.get("meta_graph_version") or "v20.0").strip()[:16] or "v20.0"
            waba_id = (request.POST.get("meta_waba_id") or "").strip()[:64]
            secret = (request.POST.get("meta_app_secret") or "").strip()
            label = (request.POST.get("label") or "").strip()[:120] or "Meta Cloud API"

            if selected and selected.provider == WhatsAppAccount.Provider.META_CLOUD_API and not token:
                token = str(selected.meta_access_token or "").strip()

            if not pid or not token:
                messages.error(request, "Phone Number ID and Access Token are required for Meta Cloud API.")
                return redirect(reverse("whatsapp:setup_wizard") + "?mode=business" + (f"&account={selected.id}" if selected else ""))

            # Validate configuration without exposing credentials
            from whatsapp.providers.meta_cloud import MetaCloudWhatsAppClient

            test_client = MetaCloudWhatsAppClient(
                phone_number_id=pid,
                access_token=token,
                graph_version=version,
            )
            health = test_client.healthcheck()
            if not health.ok:
                err_msg = friendly_error(health.response_text or "healthcheck_failed")
                messages.error(request, f"Meta Cloud API validation failed: {err_msg[:220]}. Credentials were not saved.")
                return redirect(reverse("whatsapp:setup_wizard") + "?mode=business" + (f"&account={selected.id}" if selected else ""))

            with transaction.atomic():
                acc = selected if (selected and selected.provider == WhatsAppAccount.Provider.META_CLOUD_API) else None
                if not acc:
                    acc = WhatsAppAccount.objects.filter(
                        owner=request.user,
                        provider=WhatsAppAccount.Provider.META_CLOUD_API,
                    ).first()
                if not acc:
                    acc = WhatsAppAccount(
                        owner=request.user,
                        provider=WhatsAppAccount.Provider.META_CLOUD_API,
                    )
                acc.label = label
                acc.meta_phone_number_id = pid
                acc.meta_waba_id = waba_id
                acc.meta_graph_version = version
                acc.meta_access_token = token
                if secret:
                    acc.meta_app_secret = secret
                acc.status = WhatsAppAccount.Status.CONNECTED
                acc.is_active_provider = True
                acc.save()

                WhatsAppAccount.objects.filter(owner=request.user).exclude(id=acc.id).update(is_active_provider=False)

            messages.success(request, "Meta WhatsApp Cloud API verified and connected successfully.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?mode=business&account={acc.id}")

        if action == "connect_ultramsg":
            from whatsapp.views import _get_global_setting, _set_global_setting

            instance_id = (request.POST.get("ultramsg_instance_id") or "").strip()
            token = (request.POST.get("ultramsg_token") or "").strip()

            if not token:
                token = str(_get_global_setting("wa_ultramsg_token", "") or "").strip()

            if not instance_id or not token:
                messages.error(request, "UltraMsg Instance ID and Token are required.")
                return redirect(reverse("whatsapp:setup_wizard") + "?mode=business")

            is_valid = False
            err_msg = ""
            try:
                test_url = f"https://api.ultramsg.com/{instance_id}/instance/status"
                resp = requests.get(test_url, params={"token": token}, timeout=10)
                data = resp.json() if resp.ok else {}
                if resp.ok and isinstance(data, dict) and not data.get("error"):
                    is_valid = True
                else:
                    err_msg = str(data.get("error") if isinstance(data, dict) else (resp.text or "Invalid UltraMsg credentials"))
            except Exception as e:
                err_msg = str(e)

            if not is_valid:
                messages.error(request, f"UltraMsg validation failed: {err_msg[:220]}. Please verify your credentials.")
                return redirect(reverse("whatsapp:setup_wizard") + "?mode=business")

            _set_global_setting("wa_enabled", True, by_user=request.user)
            _set_global_setting("wa_provider", "ultramsg", by_user=request.user)
            _set_global_setting("wa_ultramsg_instance_id", instance_id, by_user=request.user)
            _set_global_setting("wa_ultramsg_token", token, by_user=request.user)

            messages.success(request, "UltraMsg Business API verified and saved successfully.")
            return redirect(reverse("whatsapp:setup_wizard") + "?mode=business")

        if action == "disconnect_business_api":
            if selected and selected.provider == WhatsAppAccount.Provider.META_CLOUD_API:
                selected.status = WhatsAppAccount.Status.DISCONNECTED
                selected.is_active_provider = False
                selected.save(update_fields=["status", "is_active_provider", "updated_at"])
            from whatsapp.views import _set_global_setting
            _set_global_setting("wa_enabled", False, by_user=request.user)
            messages.success(request, "WhatsApp Business API disconnected.")
            return redirect(reverse("whatsapp:setup_wizard") + "?mode=business")

        if action == "create_account":
            provider = (request.POST.get("provider") or WhatsAppAccount.Provider.WEB_GATEWAY).strip()
            label = (request.POST.get("label") or "").strip()[:120]
            phone_number_raw = (request.POST.get("phone_number") or "").strip()[:32]
            phone_number = normalize_wa_phone(phone_number_raw, default_country_code=_default_country_code())

            meta_phone_number_id = (request.POST.get("meta_phone_number_id") or "").strip()[:64]
            meta_waba_id = (request.POST.get("meta_waba_id") or "").strip()[:64]
            meta_graph_version = (request.POST.get("meta_graph_version") or "v20.0").strip()[:16] or "v20.0"
            meta_access_token = (request.POST.get("meta_access_token") or "").strip()
            meta_app_secret = (request.POST.get("meta_app_secret") or "").strip()

            gateway_base_url = (request.POST.get("gateway_base_url") or "").strip()[:255] or (_default_gateway_base_url() or "").strip()[:255]
            gateway_api_key = (request.POST.get("gateway_api_key") or "").strip() or (_default_gateway_api_key() or "").strip()
            gateway_session_id = (request.POST.get("gateway_session_id") or "").strip()[:120]
            if provider == WhatsAppAccount.Provider.WEB_GATEWAY and not gateway_session_id:
                gateway_session_id = uuid.uuid4().hex

            try:
                acc = WhatsAppAccount.objects.create(
                    owner=request.user,
                    label=label,
                    phone_number=phone_number or phone_number_raw,
                    provider=provider,
                    status=WhatsAppAccount.Status.DISCONNECTED,
                    meta_phone_number_id=meta_phone_number_id,
                    meta_waba_id=meta_waba_id,
                    meta_graph_version=meta_graph_version,
                    gateway_base_url=gateway_base_url,
                    gateway_session_id=gateway_session_id,
                )
                if meta_access_token:
                    acc.meta_access_token = meta_access_token
                if meta_app_secret:
                    acc.meta_app_secret = meta_app_secret
                if gateway_api_key:
                    acc.gateway_api_key = gateway_api_key
                acc.save()
                _ensure_operator_for_user(owner=request.user, account=acc)
                messages.success(request, "WhatsApp account added. Continue setup below.")
                mode_param = "business" if provider == WhatsAppAccount.Provider.META_CLOUD_API else "personal"
                return redirect(reverse("whatsapp:setup_wizard") + f"?mode={mode_param}&account={acc.id}")
            except Exception:
                messages.error(request, "Failed to add WhatsApp account. Check details / duplicates.")
                return redirect(reverse("whatsapp:setup_wizard"))

        if action == "update_account" and selected:
            try:
                if selected.provider == WhatsAppAccount.Provider.META_CLOUD_API:
                    selected.meta_phone_number_id = (request.POST.get("meta_phone_number_id") or "").strip()[:64]
                    selected.meta_waba_id = (request.POST.get("meta_waba_id") or "").strip()[:64]
                    selected.meta_graph_version = (request.POST.get("meta_graph_version") or "v20.0").strip()[:16] or "v20.0"
                    token = (request.POST.get("meta_access_token") or "").strip()
                    secret = (request.POST.get("meta_app_secret") or "").strip()
                    if token:
                        selected.meta_access_token = token
                    if secret:
                        selected.meta_app_secret = secret

                if selected.provider == WhatsAppAccount.Provider.WEB_GATEWAY:
                    selected.gateway_base_url = (request.POST.get("gateway_base_url") or "").strip()[:255] or (_default_gateway_base_url() or "").strip()[:255]
                    api_key = (request.POST.get("gateway_api_key") or "").strip()
                    sess = (request.POST.get("gateway_session_id") or "").strip()[:120]
                    if api_key:
                        selected.gateway_api_key = api_key
                    if sess:
                        selected.gateway_session_id = sess
                    if not (selected.gateway_session_id or "").strip():
                        selected.gateway_session_id = uuid.uuid4().hex
                    if not (selected.gateway_api_key or "").strip():
                        selected.gateway_api_key = (_default_gateway_api_key() or "").strip()

                selected.save()
                _ensure_operator_for_user(owner=request.user, account=selected)
                messages.success(request, "Settings saved.")
            except Exception:
                messages.error(request, "Failed to save settings.")
            mode_param = "business" if selected.provider == WhatsAppAccount.Provider.META_CLOUD_API else "personal"
            return redirect(reverse("whatsapp:setup_wizard") + f"?mode={mode_param}&account={selected.id}")

        if action == "request_qr" and selected:
            if selected.provider != WhatsAppAccount.Provider.WEB_GATEWAY:
                messages.error(request, "QR is supported only for Web Gateway accounts.")
                return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")
            try:
                if not (selected.gateway_session_id or "").strip():
                    selected.gateway_session_id = uuid.uuid4().hex
                    selected.save(update_fields=["gateway_session_id", "updated_at"])

                ok, payload, is_connected = _request_qr_and_store_session(account=selected)
                if ok:
                    messages.success(
                        request,
                        "Already connected."
                        if is_connected
                        else "QR requested. Scan it from WhatsApp on your phone (Linked devices).",
                    )
                else:
                    err = friendly_error(payload or "qr_request_failed")
                    messages.error(request, f"QR request failed: {err[:220]}")
            except Exception:
                messages.error(request, "Failed to request QR. Check gateway settings.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?mode=personal&account={selected.id}")

        if action == "reconnect" and selected:
            if selected.provider != WhatsAppAccount.Provider.WEB_GATEWAY:
                messages.error(request, "Reconnect is supported only for Web Gateway accounts.")
                return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")
            try:
                if not (selected.gateway_session_id or "").strip():
                    selected.gateway_session_id = uuid.uuid4().hex
                    selected.save(update_fields=["gateway_session_id", "updated_at"])

                ok, payload, is_connected = _request_qr_and_store_session(account=selected)
                if ok:
                    messages.success(
                        request,
                        "Connected."
                        if is_connected
                        else "Reconnect started. Scan the latest QR.",
                    )
                else:
                    err = friendly_error(payload or "reconnect_failed")
                    messages.error(request, f"Reconnect failed: {err[:220]}")
            except Exception:
                messages.error(request, "Failed to reconnect. Check gateway settings.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?mode=personal&account={selected.id}")

        if action == "send_test" and selected:
            to_raw = (request.POST.get("test_to_number") or "").strip()
            text = (request.POST.get("test_message_text") or "").strip() or "Hello! WhatsApp setup test message."
            if not to_raw:
                messages.error(request, "Test To number is required.")
                return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")
            try:
                from whatsapp.services.provider_clients import send_text as send_text_out

                to = normalize_wa_phone(to_raw, default_country_code=_default_country_code())
                res = send_text_out(account=selected, to=to, text=text)
                WhatsAppMessage.objects.create(
                    owner=request.user,
                    whatsapp_account=selected,
                    direction=WhatsAppMessage.Direction.OUTBOUND,
                    from_number=(selected.phone_number or "").strip(),
                    to_number=to or to_raw,
                    body=text,
                    message_type="text",
                    provider_message_id=res.provider_message_id,
                    raw_payload={"provider": res.provider, "status_code": res.status_code, "response": (res.response_text or "")[:5000]},
                    status=WhatsAppMessage.Status.PROCESSED if res.ok else WhatsAppMessage.Status.FAILED,
                    error="" if res.ok else (res.response_text or "")[:2000],
                    parsed_intent="setup_test",
                )
                if res.ok:
                    messages.success(request, f"Test message sent to {to or to_raw}.")
                else:
                    err = friendly_error(res.response_text or "send_failed")
                    messages.error(request, f"Test failed: {err[:220]}")
            except Exception:
                messages.error(request, "Failed to send test message.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")

        if action == "healthcheck" and selected:
            try:
                from whatsapp.services.provider_clients import healthcheck

                res = healthcheck(selected)
                if selected.provider == WhatsAppAccount.Provider.META_CLOUD_API:
                    selected.status = WhatsAppAccount.Status.CONNECTED if res.ok else WhatsAppAccount.Status.ERROR
                    selected.save(update_fields=["status", "updated_at"])
                if res.ok:
                    messages.success(request, "Healthcheck OK.")
                else:
                    err = friendly_error(res.response_text or "healthcheck_failed")
                    messages.error(request, f"Healthcheck failed: {err[:220]}")
            except Exception:
                messages.error(request, "Healthcheck failed.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")

        if action == "restart_gateway_service" and selected:
            if selected.provider != WhatsAppAccount.Provider.WEB_GATEWAY:
                messages.error(request, "Gateway restart is supported only for Web Gateway accounts.")
                return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")
            try:
                from whatsapp.services.gateway_autostart import restart_local_gateway

                ok = restart_local_gateway()
                if ok:
                    messages.success(request, "Gateway restart triggered. Wait 5-10 seconds, then Request QR again.")
                else:
                    messages.error(request, "Gateway restart not available (non-local gateway or permission issue).")
            except Exception:
                messages.error(request, "Gateway restart failed.")
            return redirect(reverse("whatsapp:setup_wizard") + f"?account={selected.id}")

        messages.error(request, "Invalid action.")
        return redirect(reverse("whatsapp:setup_wizard") + (f"?account={selected.id}" if selected else ""))

    # Computed mode + URLs + session data
    mode = (request.GET.get("mode") or "").strip().lower()
    if not mode:
        if selected and selected.provider == WhatsAppAccount.Provider.META_CLOUD_API:
            mode = "business"
        else:
            mode = "personal"

    gw_available = is_gateway_available(selected.gateway_base_url if selected else "")

    # Masked meta token
    masked_meta_access_token = ""
    if selected and selected.meta_access_token:
        t = str(selected.meta_access_token).strip()
        masked_meta_access_token = ("•" * (len(t) - 4)) + t[-4:] if len(t) > 4 else "••••"

    # Global UltraMsg settings
    from whatsapp.views import _get_global_setting
    ultramsg_instance_id = str(_get_global_setting("wa_ultramsg_instance_id", "") or "").strip()
    ultramsg_token = str(_get_global_setting("wa_ultramsg_token", "") or "").strip()
    masked_ultramsg_token = ("•" * (len(ultramsg_token) - 4)) + ultramsg_token[-4:] if len(ultramsg_token) > 4 else ("••••" if ultramsg_token else "")
    ultramsg_configured = bool(ultramsg_instance_id and ultramsg_token)

    meta_webhook_url = ""
    gateway_webhook_url = ""
    latest_session = None
    latest_qr_payload = ""
    if selected:
        meta_webhook_url = request.build_absolute_uri(reverse("whatsapp_meta_webhook", kwargs={"account_id": str(selected.id)}))
        gateway_webhook_url = request.build_absolute_uri(
            reverse("whatsapp_gateway_inbound_webhook", kwargs={"account_id": str(selected.id)})
        )
        latest_session = WhatsAppSession.objects.filter(account=selected).order_by("-updated_at").first()
        if latest_session and latest_session.qr_payload:
            qp = str(latest_session.qr_payload).strip()
            if qp.startswith("data:image"):
                latest_qr_payload = qp
            elif qp.startswith("{"):
                try:
                    j = json.loads(qp)
                    if isinstance(j, dict) and str(j.get("qr") or "").startswith("data:image"):
                        latest_qr_payload = str(j.get("qr"))
                except Exception:
                    pass

    return render(
        request,
        "whatsapp/setup_wizard.html",
        {
            "accounts": accounts,
            "selected": selected,
            "mode": mode,
            "gw_available": gw_available,
            "masked_meta_access_token": masked_meta_access_token,
            "ultramsg_instance_id": ultramsg_instance_id,
            "masked_ultramsg_token": masked_ultramsg_token,
            "ultramsg_configured": ultramsg_configured,
            "meta_webhook_url": meta_webhook_url,
            "gateway_webhook_url": gateway_webhook_url,
            "latest_session": latest_session,
            "latest_qr_payload": latest_qr_payload,
            "default_gateway_base_url": _default_gateway_base_url(),
            "default_gateway_api_key": _default_gateway_api_key(),
            "quick_demo_default_number": ((selected.phone_number or "").strip() if selected else "")
            or (getattr(request.user, "mobile", "") or "").strip()
            or "9555733478",
        },
    )


def _map_gateway_status_to_models(*, gateway_status: str, is_ready: bool, has_qr: bool, ok: bool) -> tuple[str, str]:
    if not ok:
        return WhatsAppSession.Status.ERROR, WhatsAppAccount.Status.ERROR

    st = (gateway_status or "").strip().lower()
    if is_ready or st == "ready":
        return WhatsAppSession.Status.CONNECTED, WhatsAppAccount.Status.CONNECTED

    if st in {"qr", "new", "initializing"}:
        return (
            WhatsAppSession.Status.QR_REQUIRED if has_qr or st == "qr" else WhatsAppSession.Status.NEW,
            WhatsAppAccount.Status.CONNECTING,
        )

    if st in {"disconnected", "logged_out"}:
        return WhatsAppSession.Status.DISCONNECTED, WhatsAppAccount.Status.DISCONNECTED

    if st in {"auth_failure", "error"}:
        return WhatsAppSession.Status.ERROR, WhatsAppAccount.Status.ERROR

    return WhatsAppSession.Status.NEW, WhatsAppAccount.Status.CONNECTING


@login_required
def whatsapp_setup_poll(request):
    """
    JSON poll endpoint used by the setup wizard for:
    - live connection indicator
    - QR auto-refresh (every 5 seconds)
    - Gateway availability checking

    Query:
      ?account=<uuid>
    """
    account_id = (request.GET.get("account") or "").strip()
    if not account_id:
        gw_avail = is_gateway_available()
        return JsonResponse({
            "ok": True,
            "gateway_available": gw_avail,
            "gateway_status": "ready" if gw_avail else "offline",
            "error": "" if gw_avail else friendly_error("gateway_unreachable"),
            "is_connected": False,
            "qr_payload": "",
        })

    account = get_object_or_404(WhatsAppAccount, id=account_id, owner=request.user)

    if account.provider != WhatsAppAccount.Provider.WEB_GATEWAY:
        return JsonResponse({
            "ok": True,
            "provider": account.provider,
            "account_status": account.status,
            "is_connected": bool(account.status == WhatsAppAccount.Status.CONNECTED),
            "gateway_available": True,
            "qr_payload": "",
        })

    from whatsapp.services.provider_clients import get_outbound_client
    from whatsapp.providers.web_gateway import WebGatewayWhatsAppClient

    # Quick non-blocking gateway availability check
    gw_online = is_gateway_available(account.gateway_base_url)
    if not gw_online:
        err = friendly_error("gateway_unreachable")
        return JsonResponse(
            {
                "ok": False,
                "error": err,
                "gateway_available": False,
                "provider": account.provider,
                "account_status": account.status,
                "session_status": WhatsAppSession.Status.DISCONNECTED,
                "gateway_status": "offline",
                "is_connected": False,
                "qr_payload": "",
                "last_error": err,
                "last_qr_at": None,
            }
        )

    # Ensure gateway creds/base_url/session are present
    updated = []
    if not (account.gateway_base_url or "").strip():
        account.gateway_base_url = _default_gateway_base_url()
        updated.append("gateway_base_url")
    if not (account.gateway_api_key or "").strip():
        account.gateway_api_key = _default_gateway_api_key()
        updated.append("gateway_api_key")
    if not (account.gateway_session_id or "").strip():
        account.gateway_session_id = uuid.uuid4().hex
        updated.append("gateway_session_id")
    if updated:
        account.save(update_fields=updated + ["updated_at"])

    client = get_outbound_client(account)
    if not isinstance(client, WebGatewayWhatsAppClient):
        return JsonResponse({"ok": False, "error": "unsupported_provider"}, status=400)

    gateway_status = ""
    is_ready = False
    qr_image = ""
    qr_text = ""
    last_qr_at = None
    gateway_last_error = ""
    ok = False
    err = ""

    # 1) Try lightweight status endpoint (pure read-only status polling)
    # Task 2: Status polling must not start/restart WhatsApp session on every poll
    st_res = client.get_status()
    ok = bool(st_res.ok)
    if st_res.ok:
        try:
            payload = json.loads(st_res.response_text or "{}")
        except Exception:
            payload = {}
        gateway_status = str(payload.get("status") or "")
        is_ready = bool(payload.get("is_ready") or payload.get("is_logged_in") or False) or (
            str(payload.get("status") or "").strip().lower() in ("ready", "connected", "inchat", "islogged")
        )
        gateway_last_error = str(payload.get("last_error") or "")
        qr_image = str(payload.get("qr_image") or "")
        qr_text = str(payload.get("qr") or "")
        if (not qr_image) and payload.get("qr") and str(payload.get("qr")).startswith("data:image"):
            qr_image = str(payload.get("qr"))
        last_qr_at = payload.get("last_qr_at")
    else:
        err = friendly_error(st_res.response_text or "gateway_offline")
        return JsonResponse(
            {
                "ok": False,
                "error": err,
                "gateway_available": False,
                "provider": account.provider,
                "account_status": account.status,
                "session_status": WhatsAppSession.Status.DISCONNECTED,
                "gateway_status": "offline",
                "is_connected": False,
                "qr_payload": "",
                "last_error": err[:400],
                "last_qr_at": None,
            }
        )

    sess = WhatsAppSession.objects.filter(account=account).order_by("-updated_at").first()
    if not sess:
        sess = WhatsAppSession.objects.create(account=account)

    # Retain existing valid QR code if status did not return one while still connecting
    if not qr_image and not is_ready and sess.qr_payload and sess.qr_payload.startswith("data:image"):
        qr_image = sess.qr_payload

    has_qr = bool((qr_image or "").startswith("data:image"))
    sess_status, acc_status = _map_gateway_status_to_models(
        gateway_status=gateway_status,
        is_ready=is_ready,
        has_qr=has_qr,
        ok=ok,
    )

    qr_payload = "" if sess_status == WhatsAppSession.Status.CONNECTED else (qr_image if (qr_image or "").startswith("data:image") else "")

    update_fields: list[str] = []
    now = timezone.now()
    qr_payload_changed = (sess.qr_payload or "") != (qr_payload or "")

    if sess.status != sess_status:
        sess.status = sess_status
        update_fields.append("status")
    if qr_payload_changed:
        sess.qr_payload = qr_payload or ""
        update_fields.append("qr_payload")
    if sess_status == WhatsAppSession.Status.CONNECTED and not sess.last_connected_at:
        sess.last_connected_at = now
        update_fields.append("last_connected_at")
    if has_qr and (qr_payload_changed or not sess.last_qr_at):
        sess.last_qr_at = now
        update_fields.append("last_qr_at")
    if not ok and err:
        new_err = friendly_error(err)[:2000]
        if (sess.last_error or "") != new_err:
            sess.last_error = new_err
            update_fields.append("last_error")

    old_meta = dict(sess.meta or {})
    meta = dict(old_meta)
    if meta.get("gateway_status") != (gateway_status or ""):
        meta["gateway_status"] = gateway_status or ""
    if last_qr_at is not None:
        meta["gateway_last_qr_at"] = last_qr_at
    if meta != old_meta:
        sess.meta = meta
        update_fields.append("meta")

    if update_fields:
        sess.save(update_fields=update_fields + ["updated_at"])

    if account.status != acc_status:
        account.status = acc_status
        account.save(update_fields=["status", "updated_at"])

    return JsonResponse(
        {
            "ok": ok,
            "gateway_available": True,
            "error": (friendly_error(err)[:240] if (not ok and err) else ""),
            "provider": account.provider,
            "account_status": account.status,
            "session_status": sess.status,
            "gateway_status": gateway_status or "",
            "is_connected": bool(sess.status == WhatsAppSession.Status.CONNECTED),
            "qr_payload": qr_payload or "",
            "last_error": (sess.last_error or "")[:400],
            "last_qr_at": (sess.last_qr_at.isoformat() if sess.last_qr_at else None),
        }
    )
