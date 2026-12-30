import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from core_settings.models import CompanySettings
from apps.platform.workforce.models import TeamChannel, TeamMessage
from core_settings.communication_views import get_or_create_direct_channel, get_or_create_employee_profile

User = get_user_model()

print("=" * 70)
print("REAL-TIME COMMUNICATION & TWO-SESSION ACCEPTANCE")
print("=" * 70)

# 1. Inspect configured ASGI / Channels settings
from django.conf import settings
print(f"ASGI Application: {getattr(settings, 'ASGI_APPLICATION', None)}")
print(f"Channel Layers: {getattr(settings, 'CHANNEL_LAYERS', None)}")

# 2. Setup two isolated users: Session A (Staff) & Session B (Admin)
u_staff = User.objects.filter(is_staff=True).first()
u_admin = User.objects.filter(is_superuser=True).first()
assert u_staff and u_admin, "Staff and Admin users required!"

cs = CompanySettings.objects.first()
from apps.platform.core.models import Tenant
tenant = getattr(cs, 'tenant', None) or Tenant.objects.first()
company = getattr(cs, 'company', None)
if not tenant:
    tenant, _ = Tenant.objects.get_or_create(slug="audit-tenant", defaults={"name": "Audit Tenant", "status": "active"})

# Get direct channel
channel = get_or_create_direct_channel(tenant, company, u_staff, u_admin)
print(f"Channel Verified: #{channel.id} '{channel.name}' (Tenant: {channel.tenant})")

# 3. Session A sends a message
client_a = Client()
client_a.force_login(u_staff)
payload = {
    "channel_id": channel.id,
    "message": "Step 53 Production Audit: Real-time message exchange test."
}
res_a = client_a.post("/company/communication/send/", payload, HTTP_X_REQUESTED_WITH="XMLHttpRequest", follow=False)
assert res_a.status_code == 200, f"Session A failed to send message! Got {res_a.status_code}"
msg_data = res_a.json()
assert msg_data.get("success") is True, f"Response not OK: {msg_data}"
print(f"[PASS] Session A Dispatched Message: ID={msg_data.get('message_id')}")

# 4. Session B retrieves and replies
client_b = Client()
client_b.force_login(u_admin)
res_b_hub = client_b.get(f"/company/communication/?channel_id={channel.id}")
assert res_b_hub.status_code == 200, f"Session B failed to load communication hub: {res_b_hub.status_code}"
hub_html = res_b_hub.content.decode("utf-8")
assert "Step 53 Production Audit" in hub_html, "Sent message not found in Session B communication hub!"
print(f"[PASS] Session B Received and Rendered Message in Channel #{channel.id}.")

# Session B sends reply
payload_reply = {
    "channel_id": channel.id,
    "message": "Step 53 Production Audit: Acknowledged by Session B."
}
res_b_reply = client_b.post("/company/communication/send/", payload_reply, HTTP_X_REQUESTED_WITH="XMLHttpRequest", follow=False)
assert res_b_reply.status_code == 200, f"Session B failed to reply! Got {res_b_reply.status_code}"
print(f"[PASS] Session B Dispatched Reply.")

# 5. Unauthorized User Blocked from Channel
u_unauth = User.objects.filter(is_staff=False, is_superuser=False).exclude(id__in=[u_staff.id, u_admin.id]).first()
if u_unauth:
    client_unauth = Client()
    client_unauth.force_login(u_unauth)
    res_unauth = client_unauth.get(f"/company/communication/?channel_id={channel.id}")
    # Should not show the private conversation
    unauth_html = res_unauth.content.decode("utf-8")
    assert "Step 53 Production Audit" not in unauth_html, "Unauthorized user saw private channel messages!"
    print(f"[PASS] Unauthorized User Denied Access to Channel #{channel.id} Messages.")

print("=" * 70)
print("REAL-TIME COMMUNICATION AUDIT PASSED")
print("=" * 70)
