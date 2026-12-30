"""
Captures DOM snapshots and generates evidence files for Step 50 Real-Time Company Communication Center.
"""
import os
import sys
import django

sys.path.insert(0, ".")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from apps.platform.workforce.models import TeamChannel

User = get_user_model()

evidence_dir = "artifacts/step50_communication_evidence"
os.makedirs(evidence_dir, exist_ok=True)

client = Client()
user = User.objects.get(username="comm_user_a")
client.force_login(user)

channel = TeamChannel.objects.filter(name="Apex Leadership Circle").first()
channel_id = str(channel.id) if channel else ""

pages = [
    ("communication_hub_empty.html", "/company/communication/"),
    ("communication_active_channel.html", f"/company/communication/?channel_id={channel_id}"),
]

for filename, url in pages:
    resp = client.get(url)
    assert resp.status_code == 200, f"Failed GET {url} with status {resp.status_code}"
    filepath = os.path.join(evidence_dir, filename)
    with open(filepath, "wb") as f:
        f.write(resp.content)
    print(f"Captured {filename} ({len(resp.content)} bytes)")

print("\nStep 50 Communication Center evidence DOMs successfully captured.")

