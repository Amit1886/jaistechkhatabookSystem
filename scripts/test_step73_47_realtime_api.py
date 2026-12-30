import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from realtime.services.publisher import publish_tenant_erp_event
from realtime.models import RealtimeEvent

User = get_user_model()
u1 = User.objects.filter(is_superuser=True).first()

print("=" * 80)
print("TESTING REAL-TIME TENANT-SCOPED EVENT ARCHITECTURE & APIS")
print("=" * 80)

# 1. Test publish_tenant_erp_event
envelope = publish_tenant_erp_event(
    tenant_id=u1.id,
    event_type="test.erp_ping",
    entity_type="system",
    entity_id="999",
    action="ping",
    payload={"test": True}
)
print("[1] Event published:", envelope.get("event_id"), envelope.get("event_type"))
assert envelope.get("tenant_id") == u1.id
assert envelope.get("schema_version") == "1.0"

# Verify event in RealtimeEvent DB table
latest_event = RealtimeEvent.objects.filter(channel=f"tenant_{u1.id}").order_by("-id").first()
print("[2] DB event persisted:", latest_event.id, latest_event.channel, latest_event.event_type)
assert latest_event is not None
assert latest_event.event_type == "test.erp_ping"

# 2. Test Realtime Health API endpoint
client = Client()
client.force_login(u1)
resp = client.get("/api/v1/realtime/health/?poll=1")
print("[3] Health API response:", resp.status_code, resp.json())
assert resp.status_code == 200
assert resp.json().get("status") == "healthy"
assert resp.json().get("fallback_mode") is True

# 3. Test Balance Sheet view
bs_resp = client.get("/reports/balance-sheet/")
print("[4] Balance Sheet HTML view response:", bs_resp.status_code)
assert bs_resp.status_code == 200
assert "Balance Sheet" in bs_resp.content.decode("utf-8")

# 4. Test Cross-Tenant isolation in Realtime API
other_user = User.objects.exclude(id=u1.id).exclude(is_superuser=True).first()
if other_user:
    client_other = Client()
    client_other.force_login(other_user)
    resp_other = client_other.get("/api/v1/realtime/events/")
    print("[5] Other user events count:", len(resp_other.json().get("results", [])))
    for ev in resp_other.json().get("results", []):
        assert ev.get("channel") == f"tenant_{other_user.id}"

print("\nALL BACKEND API & TENANT EVENT TESTS PASSED SUCCESSFULLY!")
