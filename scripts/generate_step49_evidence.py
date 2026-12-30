"""
Captures DOM snapshots and generates evidence files for Step 49 Company Management Center.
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
from apps.platform.identity.models import Company

User = get_user_model()

evidence_dir = "artifacts/step49_company_management_evidence"
os.makedirs(evidence_dir, exist_ok=True)

client = Client()
user = User.objects.get(username="test_step49_multi")
client.force_login(user)

comp = Company.objects.filter(name__startswith="Multi Alpha").first() or Company.objects.first()
comp_id = str(comp.id)

pages = [
    ("overview.html", f"/company/?company_id={comp_id}"),
    ("profile.html", f"/company/profile/?company_id={comp_id}"),
    ("create.html", "/company/create/"),
    ("branches.html", f"/company/branches/?company_id={comp_id}"),
    ("users.html", f"/company/users/?company_id={comp_id}"),
    ("roles.html", f"/company/roles/?company_id={comp_id}"),
    ("reports.html", f"/company/reports/?company_id={comp_id}"),
    ("subscriptions.html", f"/company/subscriptions/?company_id={comp_id}"),
]

for filename, url in pages:
    resp = client.get(url)
    assert resp.status_code == 200, f"Failed GET {url} with status {resp.status_code}"
    filepath = os.path.join(evidence_dir, filename)
    with open(filepath, "wb") as f:
        f.write(resp.content)
    print(f"Captured {filename} ({len(resp.content)} bytes)")

print("\nAll 8 Company Management Center evidence DOMs successfully captured.")

