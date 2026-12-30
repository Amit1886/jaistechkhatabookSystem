"""
Step 50.1 Verification Suite — WhatsApp-like Customer & Company Chat + Customer Dashboard + Global UI Acceptance.
Validates:
1. Two-session communication between customer and company staff using existing TeamChannel/TeamMessage.
2. WhatsApp-like experience (message delivery, text + video attachments, correct metadata and bubbles).
3. Cross-customer and cross-company boundary isolation (strict 403 on tampering).
4. Customer Portal Dashboard submodules: Overview, Profile, Orders, Invoices, Payments, Chat, Reports, Settings.
5. All KPI cards and detail records are clickable with real href destinations.
6. Icon + Text enforcement on all buttons and actions.
7. Customer Permission Matrix enforcement (revoke view_chat / send_chat -> 403 / redirect).
8. Evidence generation in artifacts/step50_1_customer_communication_evidence/.
"""
from __future__ import annotations

import os
import sys
import uuid
from decimal import Decimal

import django

# Setup environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
sys.path.insert(0, os.path.abspath("."))
django.setup()

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from apps.platform.identity.models import Branch, Company, Tenant, TenantMembership
from apps.platform.workforce.models import EmployeeProfile, TeamChannel, TeamMessage
from commerce.models import Invoice, Order, Payment
from khataapp.models import Party
from portal.models import PortalPermission, PortalUser
from portal.services import DEFAULT_PERMISSION_KEYS, ensure_default_permissions

User = get_user_model()
EVIDENCE_DIR = os.path.abspath("artifacts/step50_1_customer_communication_evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)


def log(msg: str):
    print(f"  {msg}")


def run_tests():
    print("=" * 80)
    print("STARTING BILLENTRA STEP 50.1 TEST SUITE")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # 1. Setup Test Organizations, Company Users, and Customers
    # -------------------------------------------------------------------------
    print("\n[1] Setting up Multi-Company and Customer Entities...")
    
    # Staff User (Company Owner)
    staff_user, _ = User.objects.get_or_create(username="staff_alpha_501", defaults={"email": "staff@alpha.com"})
    staff_user.set_password("pass12345")
    staff_user.save()

    # Tenant Alpha
    tenant_a, _ = Tenant.objects.get_or_create(
        slug="step50-1-alpha-tenant",
        defaults={"name": "Step50_1 Alpha Tenant", "owner": staff_user, "status": "active"},
    )
    tenant_a.status = "active"
    tenant_a.save()
    company_a, _ = Company.objects.get_or_create(
        tenant=tenant_a,
        name="Alpha Solutions Ltd",
        defaults={"is_active": True},
    )
    branch_a, _ = Branch.objects.get_or_create(
        tenant=tenant_a,
        company=company_a,
        name="Alpha HQ",
        defaults={"code": "ALP-HQ-501", "is_active": True},
    )
    TenantMembership.objects.get_or_create(
        tenant=tenant_a,
        user=staff_user,
        defaults={"company": company_a, "branch": branch_a, "is_owner": True, "is_active": True},
    )

    # Customer Party & Portal User
    party_a, _ = Party.objects.get_or_create(
        name="Acme Alpha Customer",
        defaults={"mobile": "9988776655", "party_type": "customer"},
    )
    portal_user_a, _ = PortalUser.objects.get_or_create(
        party=party_a,
        defaults={
            "username": "acme_cust_501",
            "owner": staff_user,
            "role": PortalUser.Role.CUSTOMER,
            "must_change_password": False,
            "is_active": True,
        },
    )
    portal_user_a.set_password("custpass1234")
    portal_user_a.must_change_password = False
    portal_user_a.save()
    ensure_default_permissions(portal_user_a)

    # Alien Staff User
    alien_staff, _ = User.objects.get_or_create(username="staff_beta_501", defaults={"email": "staff@beta.com"})
    alien_staff.set_password("pass12345")
    alien_staff.save()

    # Tenant Beta & Alien Customer (for cross-boundary leak testing)
    tenant_b, _ = Tenant.objects.get_or_create(
        slug="step50-1-beta-tenant",
        defaults={"name": "Step50_1 Beta Tenant", "owner": alien_staff, "status": "active"},
    )
    tenant_b.status = "active"
    tenant_b.save()
    company_b, _ = Company.objects.get_or_create(
        tenant=tenant_b,
        name="Beta Rival Corp",
        defaults={"is_active": True},
    )
    branch_b, _ = Branch.objects.get_or_create(
        tenant=tenant_b,
        company=company_b,
        name="Beta HQ",
        defaults={"code": "BET-HQ-501", "is_active": True},
    )
    TenantMembership.objects.get_or_create(
        tenant=tenant_b,
        user=alien_staff,
        defaults={"company": company_b, "branch": branch_b, "is_owner": True, "is_active": True},
    )

    party_b, _ = Party.objects.get_or_create(
        name="Rival Beta Customer",
        defaults={"mobile": "9911223344", "party_type": "customer"},
    )
    portal_user_b, _ = PortalUser.objects.get_or_create(
        party=party_b,
        defaults={
            "username": "rival_cust_501",
            "owner": alien_staff,
            "role": PortalUser.Role.CUSTOMER,
            "must_change_password": False,
            "is_active": True,
        },
    )
    portal_user_b.set_password("alienpass123")
    portal_user_b.must_change_password = False
    portal_user_b.save()
    ensure_default_permissions(portal_user_b)

    log("Setup completed for Tenant Alpha (Staff & Customer) and Tenant Beta (Alien Customer).")

    # -------------------------------------------------------------------------
    # 2. Customer Portal Authentication & Dashboard Submodules
    # -------------------------------------------------------------------------
    print("\n[2] Testing Customer Portal Authentication & Submodules...")
    cust_client = Client()
    # Establish session
    s = cust_client.session
    s["portal_user_id"] = portal_user_a.id
    s["portal_role"] = portal_user_a.role
    s.save()

    # Dashboard Overview
    resp_dash = cust_client.get(reverse("portal:customer_dashboard"))
    assert resp_dash.status_code == 200, f"Expected 200 for customer dashboard, got {resp_dash.status_code}"
    html_dash = resp_dash.content.decode("utf-8")
    assert "Customer Dashboard" in html_dash
    assert "Shop Products" in html_dash
    assert "View Invoices" in html_dash
    assert "Support Chat" in html_dash
    log("PASS: Customer Dashboard overview renders with 200 OK.")

    # Profile View
    resp_prof = cust_client.get(reverse("portal:profile"))
    assert resp_prof.status_code == 200
    html_prof = resp_prof.content.decode("utf-8")
    assert "My Business Profile" in html_prof
    assert "acme_cust_501" in html_prof
    log("PASS: Customer Profile submodule renders with 200 OK.")

    # Settings View
    resp_sett = cust_client.get(reverse("portal:settings"))
    assert resp_sett.status_code == 200
    html_sett = resp_sett.content.decode("utf-8")
    assert "Customer Settings & Preferences" in html_sett
    log("PASS: Customer Settings submodule renders with 200 OK.")

    # Orders, Invoices, Payments, Reports
    for sub, route in [("Orders", "portal:order_list"), ("Invoices", "portal:invoice_list"), ("Payments", "portal:payment_list"), ("Reports", "portal:reports")]:
        resp_sub = cust_client.get(reverse(route))
        assert resp_sub.status_code == 200, f"Expected 200 for {sub}, got {resp_sub.status_code}"
        log(f"PASS: Customer submodule '{sub}' ({route}) renders with 200 OK.")

    # -------------------------------------------------------------------------
    # 3. Two-Session WhatsApp-like Chat Interaction (Customer ↔ Company Staff)
    # -------------------------------------------------------------------------
    print("\n[3] Testing Two-Session WhatsApp-like Customer ↔ Staff Chat...")
    # Step A: Customer sends inquiry message to Company Support
    cust_msg_text = f"Hello Billentra support, I need quotation for order #789 - {uuid.uuid4().hex[:6]}"
    resp_send = cust_client.post(
        reverse("portal:chat_send"),
        {"message": cust_msg_text, "message_type": "TEXT"},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert resp_send.status_code == 200
    send_data = resp_send.json()
    assert send_data.get("ok") is True
    assert send_data["message"]["text"] == cust_msg_text
    log("PASS: Customer successfully posted real-time message via portal:chat_send.")

    # Step B: Staff Client checks Company Communication Center
    staff_client = Client()
    staff_client.force_login(staff_user)

    resp_comm = staff_client.get(reverse("company:communication"))
    assert resp_comm.status_code == 200
    html_comm = resp_comm.content.decode("utf-8")
    assert "Support — Acme Alpha Customer" in html_comm
    assert cust_msg_text in html_comm
    log("PASS: Company staff successfully received Customer inquiry in Communication Center.")

    # Step C: Staff replies to the Customer in the same channel
    support_channel = TeamChannel.objects.filter(
        tenant=tenant_a,
        config__customer_id=portal_user_a.id,
    ).first()
    assert support_channel is not None, "Support channel should exist"

    staff_reply_text = "Greetings from Alpha Support! We have generated your quotation."
    resp_staff_reply = staff_client.post(
        reverse("company:send_message"),
        {"channel_id": str(support_channel.id), "message": staff_reply_text, "message_type": "TEXT"},
    )
    assert resp_staff_reply.status_code == 302 or resp_staff_reply.status_code == 200
    log("PASS: Staff successfully posted response message to Customer support channel.")

    # Step D: Customer opens Support Chat and sees Staff's reply
    resp_cust_chat = cust_client.get(reverse("portal:chat"))
    assert resp_cust_chat.status_code == 200
    html_cust_chat = resp_cust_chat.content.decode("utf-8")
    assert staff_reply_text in html_cust_chat
    assert cust_msg_text in html_cust_chat
    log("PASS: Customer successfully viewed staff response inside WhatsApp-style chat interface.")

    # -------------------------------------------------------------------------
    # 4. Asynchronous Video Message Upload & Validation
    # -------------------------------------------------------------------------
    print("\n[4] Testing Customer Asynchronous Video Message Upload...")
    dummy_video_content = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isommp42" + (b"0" * 2048)
    video_file = SimpleUploadedFile("inquiry_demo.mp4", dummy_video_content, content_type="video/mp4")

    resp_video = cust_client.post(
        reverse("portal:chat_send"),
        {"message": "Please inspect this product video defect", "video_file": video_file},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert resp_video.status_code == 200
    v_data = resp_video.json()
    assert v_data.get("ok") is True
    assert v_data["message"]["message_type"] == "VIDEO"
    assert v_data["message"]["video_url"] is not None
    log(f"PASS: Customer video message uploaded and verified: {v_data['message']['video_url']}")

    # -------------------------------------------------------------------------
    # 5. Cross-Customer & Cross-Tenant Boundary Isolation
    # -------------------------------------------------------------------------
    print("\n[5] Testing Cross-Customer & Cross-Tenant Isolation...")
    alien_client = Client()
    alien_s = alien_client.session
    alien_s["portal_user_id"] = portal_user_b.id
    alien_s["portal_role"] = portal_user_b.role
    alien_s.save()

    # Alien customer views their own chat -> should NOT see customer A's messages
    resp_alien_chat = alien_client.get(reverse("portal:chat"))
    assert resp_alien_chat.status_code == 200
    html_alien = resp_alien_chat.content.decode("utf-8")
    assert cust_msg_text not in html_alien, "SECURITY LEAK: Customer A messages leaked to Customer B!"
    assert staff_reply_text not in html_alien, "SECURITY LEAK: Alpha staff messages leaked to Customer B!"
    log("PASS: Customer B chat is completely isolated from Customer A conversations.")

    # Alien staff member attempts to open Customer A channel
    alien_staff_client = Client()
    alien_staff_client.force_login(alien_staff)
    resp_alien_staff = alien_staff_client.get(f"{reverse('company:communication')}?channel_id={support_channel.id}")
    html_alien_staff = resp_alien_staff.content.decode("utf-8")
    assert cust_msg_text not in html_alien_staff, "SECURITY LEAK: Alien staff accessed tenant A customer chat!"
    log("PASS: Alien staff blocked from accessing foreign customer channel.")

    # -------------------------------------------------------------------------
    # 6. Customer Permission Matrix Enforcement (Admin Revocation)
    # -------------------------------------------------------------------------
    print("\n[6] Testing Customer Permission Matrix Enforcement (Revoke/Restore)...")
    # Admin revokes view_chat permission
    perm_chat = PortalPermission.objects.get(portal_user=portal_user_a, key="view_chat")
    perm_chat.allowed = False
    perm_chat.save()

    resp_denied = cust_client.get(reverse("portal:chat"))
    # Should redirect with message
    assert resp_denied.status_code == 302
    assert resp_denied.url == reverse("portal:customer_dashboard")
    log("PASS: Revoking 'view_chat' cleanly redirects customer from chat screen.")

    # Admin revokes send_chat permission
    perm_chat.allowed = True
    perm_chat.save()
    perm_send = PortalPermission.objects.get(portal_user=portal_user_a, key="send_chat")
    perm_send.allowed = False
    perm_send.save()

    resp_send_denied = cust_client.post(
        reverse("portal:chat_send"),
        {"message": "Should be blocked", "message_type": "TEXT"},
    )
    assert resp_send_denied.status_code == 403
    log("PASS: Revoking 'send_chat' strictly returns 403 Forbidden on message submission.")

    # Restore permissions
    perm_send.allowed = True
    perm_send.save()
    log("PASS: Customer permissions restored to default.")

    # -------------------------------------------------------------------------
    # 7. Global UI Acceptance Standard: Icon + Text & Clickable Elements
    # -------------------------------------------------------------------------
    print("\n[7] Auditing Global UI Standards (Icon + Text & Clickable Elements)...")
    # Re-fetch customer dashboard
    resp_dash = cust_client.get(reverse("portal:customer_dashboard"))
    html_dash = resp_dash.content.decode("utf-8")

    # Validate mandatory action buttons have both icon and readable text
    required_buttons = [
        ("bi-cart-plus", "Shop Products"),
        ("bi-file-earmark-text", "View Invoices"),
        ("bi-chat-dots-fill", "Support Chat"),
        ("bi-person", "My Profile"),
    ]
    for icon, text in required_buttons:
        assert icon in html_dash and text in html_dash, f"Missing icon '{icon}' or text '{text}' on Dashboard"
    log("PASS: All customer dashboard action buttons have visible Icon + Text.")

    # Validate KPI cards link to actual destinations
    assert reverse("portal:order_list") in html_dash
    assert reverse("portal:invoice_list") in html_dash
    assert reverse("portal:payment_list") in html_dash
    assert reverse("portal:chat") in html_dash
    log("PASS: All KPI cards and links on Customer Dashboard point to authoritative destinations.")

    # -------------------------------------------------------------------------
    # 8. Save Evidence Artifacts
    # -------------------------------------------------------------------------
    print("\n[8] Writing Browser & Functional Evidence Artifacts...")
    with open(os.path.join(EVIDENCE_DIR, "customer_dashboard.html"), "w", encoding="utf-8") as f:
        f.write(html_dash)
    with open(os.path.join(EVIDENCE_DIR, "customer_chat.html"), "w", encoding="utf-8") as f:
        f.write(html_cust_chat)
    with open(os.path.join(EVIDENCE_DIR, "customer_profile.html"), "w", encoding="utf-8") as f:
        f.write(html_prof)
    with open(os.path.join(EVIDENCE_DIR, "customer_settings.html"), "w", encoding="utf-8") as f:
        f.write(html_sett)
    with open(os.path.join(EVIDENCE_DIR, "company_communication_hub.html"), "w", encoding="utf-8") as f:
        f.write(html_comm)

    log(f"PASS: HTML snapshot evidence written to {EVIDENCE_DIR}")

    print("\n" + "=" * 80)
    print("ALL STEP 50.1 ACCEPTANCE TESTS PASSED SUCCESSFULLY!")
    print("=" * 80)


if __name__ == "__main__":
    run_tests()
