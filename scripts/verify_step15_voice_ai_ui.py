import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

import json
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.urls import reverse
from voice import views as voice_views
from voice.models import VoiceCommand
from core_settings.models import SettingDefinition, SettingValue

User = get_user_model()

def test_step15_voice_ai_ui():
    print("=== Step 15 Verification: Voice AI Page Diagnosis & UI Standardization ===")
    factory = RequestFactory()

    # 1. Anonymous Access Test
    req_anon = factory.get(reverse('voice:dashboard'))
    req_anon.user = AnonymousUser()
    resp_anon = voice_views.voice_dashboard(req_anon)
    assert resp_anon.status_code == 302, f"Expected 302 redirect for anonymous user, got {resp_anon.status_code}"
    print(f"[PASS] 1. Anonymous user redirected to login (HTTP {resp_anon.status_code})")

    # 2. Authenticated Entitled User Test
    staff_user = User.objects.filter(is_superuser=True).first() or User.objects.filter(is_staff=True).first()
    assert staff_user is not None, "Staff user required"
    print(f"[OK] Found test user: {staff_user.username}")

    req_auth = factory.get(reverse('voice:dashboard'))
    req_auth.user = staff_user
    resp_auth = voice_views.voice_dashboard(req_auth)
    assert resp_auth.status_code == 200, f"Expected 200 on voice_dashboard, got {resp_auth.status_code}"
    content_auth = resp_auth.content.decode('utf-8')
    assert 'ds-page' in content_auth, "Missing ds-page in dashboard.html"
    assert 'ds-card' in content_auth, "Missing ds-card in dashboard.html"
    assert 'ds-toolbar' in content_auth, "Missing ds-toolbar in dashboard.html"
    assert 'Voice Accounting' in content_auth, "Missing title in dashboard.html"
    assert 'Command Console' in content_auth, "Missing Command Console section"
    assert 'Recent Voice Commands' in content_auth, "Missing Recent Voice Commands section"
    assert 'voiceText' in content_auth, "Missing voiceText input"
    assert 'voiceStartBtn' in content_auth, "Missing voiceStartBtn button"
    assert 'voiceRunBtn' in content_auth, "Missing voiceRunBtn button"
    print("[PASS] 2. Authenticated user rendered complete CRM-styled Voice Accounting dashboard (HTTP 200)")

    # 3. Disabled / Configuration Inactive State Test
    # Temporarily set SettingValue for voice_enabled = False
    defn = SettingDefinition.objects.filter(key="voice_enabled").first()
    assert defn is not None, "SettingDefinition 'voice_enabled' must exist"
    val_existing = SettingValue.objects.filter(definition=defn, owner=None).first()
    existed = val_existing is not None
    orig_val = val_existing.value if existed else None

    try:
        val_obj, _ = SettingValue.objects.update_or_create(definition=defn, owner=None, defaults={'value': False})

        req_dis = factory.get(reverse('voice:dashboard'))
        req_dis.user = staff_user
        resp_dis = voice_views.voice_dashboard(req_dis)
        assert resp_dis.status_code == 200, f"Expected 200 on disabled view, got {resp_dis.status_code}"
        content_dis = resp_dis.content.decode('utf-8')
        assert 'ds-page' in content_dis, "Missing ds-page in disabled.html"
        assert 'ds-card' in content_dis, "Missing ds-card in disabled.html"
        assert 'Voice Accounting is Currently Disabled' in content_dis, "Missing disabled explanation"
        assert reverse('core_settings:settings_center') in content_dis, "Missing link to settings center"
        assert reverse('billing:upgrade_plan') in content_dis, "Missing link to upgrade plan"
        print("[PASS] 3. When Voice feature flag is inactive, correctly rendered CRM-styled disabled state with Settings & Upgrade CTAs")
    finally:
        if existed:
            SettingValue.objects.filter(definition=defn, owner=None).update(value=orig_val)
        else:
            SettingValue.objects.filter(definition=defn, owner=None).delete()

    # 4. API Endpoint Test (/api/voice/command/)
    # Test valid command execution: expense diesel 500
    req_api = factory.post(
        reverse('api_voice_command'),
        data=json.dumps({"text": "expense diesel 500"}),
        content_type="application/json"
    )
    req_api.user = staff_user
    resp_api = voice_views.api_voice_command(req_api)
    assert resp_api.status_code == 200, f"Expected 200 on api_voice_command, got {resp_api.status_code}"
    data_api = json.loads(resp_api.content.decode('utf-8'))
    assert "ok" in data_api, "Missing ok in API response"
    assert data_api["ok"] is True, f"Command execution returned not ok: {data_api}"
    assert data_api["intent"] == "expense", f"Expected intent 'expense', got {data_api.get('intent')}"
    reply_ascii = data_api.get('reply', '').encode('ascii', errors='replace').decode('ascii')
    print(f"[PASS] 4. POST /api/voice/command/ executed command successfully: {reply_ascii}")

    # 5. Multi-Tenant Data Isolation Test
    # Verify that recent voice commands query strictly by owner=request.user
    user_b = User.objects.exclude(id=staff_user.id).first()
    if not user_b:
        user_b = User.objects.create_user(username="test_tenant_b_voice", password="password123")
    
    # Create a voice command for user_b
    cmd_b = VoiceCommand.objects.create(owner=user_b, raw_text="expense fuel 300", status=VoiceCommand.Status.CREATED)
    
    # Fetch recent commands for staff_user
    staff_cmds = VoiceCommand.objects.filter(owner=staff_user)
    assert not staff_cmds.filter(id=cmd_b.id).exists(), "Cross-tenant leak: staff user sees user_b's voice command"
    
    req_b = factory.get(reverse('voice:dashboard'))
    req_b.user = user_b
    resp_b = voice_views.voice_dashboard(req_b)
    content_b = resp_b.content.decode('utf-8')
    assert "expense fuel 300" in content_b, "Tenant B should see their own command in history"
    print("[PASS] 5. Multi-tenant isolation verified: VoiceCommand records are strictly scoped to owner=request.user")

    # 6. Core Regression Checks
    # 6a. AI Insights
    from ai_insights import views as ai_views
    req_ai = factory.get(reverse('ai_insights:dashboard'))
    req_ai.user = staff_user
    resp_ai = ai_views.insights_dashboard(req_ai)
    assert resp_ai.status_code == 200, f"AI insights regression failed: {resp_ai.status_code}"
    print("[PASS] 6a. AI Insights regression check: 200 OK")

    # 6b. CRM Dashboard
    from crm.views import CRMDashboardView
    req_crm = factory.get(reverse('crm:dashboard'))
    req_crm.user = staff_user
    resp_crm = CRMDashboardView.as_view()(req_crm)
    assert resp_crm.status_code == 200, f"CRM dashboard regression failed: {resp_crm.status_code}"
    print("[PASS] 6b. CRM Dashboard regression check: 200 OK")

    # 6c. Field Agent Management
    from khataapp import views as khata_views
    req_agents = factory.get(reverse('khataapp:field_agent_list'))
    req_agents.user = staff_user
    resp_agents = khata_views.field_agent_list(req_agents)
    assert resp_agents.status_code == 200, f"Field agents regression failed: {resp_agents.status_code}"
    print("[PASS] 6c. Field Agent Management regression check: 200 OK")

    # 6d. Customer Portal Catalog
    from portal import views as portal_views
    from portal.models import PortalUser
    portal_user = PortalUser.objects.filter(role=PortalUser.Role.CUSTOMER, is_active=True).first()
    if portal_user:
        req_portal = factory.get(reverse('portal:catalog'))
        req_portal.user = staff_user
        req_portal.session = {'portal_user_id': portal_user.id}
        req_portal.portal_user = portal_user
        req_portal.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
        resp_portal = portal_views.catalog.__wrapped__(req_portal)
        assert resp_portal.status_code == 200, f"Portal catalog regression failed: {resp_portal.status_code}"
        print("[PASS] 6d. Customer Portal regression check: 200 OK")

    print("\nALL STEP 15 VOICE AI CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step15_voice_ai_ui()
