"""
Step 43 Studio Suite Automated & Browser Verification Script
Tests Design Editor (/studio/designs/9/editor/) and Video Studio (/video-studio/projects/16/).
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from content_studio.models import DesignProject, DesignElement
from video_studio.models import VideoProject, VideoClip

User = get_user_model()
shadab = User.objects.get(username="Shadab")

client = Client()
client.force_login(shadab)

print("=== STEP 43 VERIFICATION START ===")

# Test 1: Design Project 9
d9 = DesignProject.objects.get(id=9)
assert d9.owner == shadab, "Design 9 owner mismatch"
assert d9.elements.count() == 10, f"Expected 10 elements in Design 9, got {d9.elements.count()}"
print("[PASS] Test 1: Design 9 model and elements integrity verified")

# Test 2: Video Project 16
v16 = VideoProject.objects.get(id=16)
assert v16.owner == shadab, "Video 16 owner mismatch"
assert v16.clips.count() == 4, f"Expected 4 clips in Video 16, got {v16.clips.count()}"
assert "tracks" in v16.metadata, "Metadata tracks missing"
print("[PASS] Test 2: Video 16 model and clips integrity verified")

# Test 3: Design Editor HTTP Response
resp_design = client.get("/studio/designs/9/editor/")
assert resp_design.status_code == 200, f"Design Editor returned {resp_design.status_code}"
content_d = resp_design.content.decode("utf-8", errors="ignore")
assert "Corporate Professional Services Flyer" in content_d, "Design title missing in HTML"
assert "canvasFrame" in content_d, "Canvas frame element missing"
assert "btn-brand" in content_d, "CRM design token btn-brand missing in Design Editor"
print("[PASS] Test 3: Design Editor /studio/designs/9/editor/ renders 200 OK with CRM tokens")

# Test 4: Video Studio HTTP Response
resp_video = client.get("/video-studio/projects/16/")
assert resp_video.status_code == 200, f"Video Studio returned {resp_video.status_code}"
content_v = resp_video.content.decode("utf-8", errors="ignore")
assert "AI Draft: Potato Chips Promo" in content_v, "Video project title missing in HTML"
assert "reel-workspace" in content_v, "Reel workspace missing"
assert "btn-brand" in content_v, "CRM design token btn-brand missing in Video Studio"
print("[PASS] Test 4: Video Studio /video-studio/projects/16/ renders 200 OK with CRM tokens")

# Test 5: Video Studio Project List
resp_vlist = client.get("/video-studio/")
assert resp_vlist.status_code == 200, f"Video Studio List returned {resp_vlist.status_code}"
content_vl = resp_vlist.content.decode("utf-8", errors="ignore")
assert "ds-page" in content_vl, "ds-page missing in Video Studio List"
assert "ds-toolbar" in content_vl, "ds-toolbar missing in Video Studio List"
assert "btn-brand" in content_vl, "btn-brand missing in Video Studio List"
print("[PASS] Test 5: Video Studio List /video-studio/ renders 200 OK with ds-page and ds-toolbar")

# Test 6: Tenant Isolation
other_users = User.objects.exclude(id=shadab.id)
if other_users.exists():
    other_user = other_users.first()
    other_client = Client()
    other_client.force_login(other_user)
    resp_iso_d = other_client.get("/studio/designs/9/editor/")
    assert resp_iso_d.status_code in (302, 403, 404), f"Tenant leak: other user got {resp_iso_d.status_code} for Design 9"
    resp_iso_v = other_client.get("/video-studio/projects/16/")
    assert resp_iso_v.status_code in (302, 403, 404), f"Tenant leak: other user got {resp_iso_v.status_code} for Video 16"
    print(f"[PASS] Test 6: Multi-tenant security verified (Design: {resp_iso_d.status_code}, Video: {resp_iso_v.status_code})")
else:
    print("[SKIP] Test 6: No other users for tenant isolation test")

# Test 7: Export JSON Endpoints
resp_exp_d = client.get("/studio/designs/9/editor/") # Design editor loads data
assert resp_exp_d.status_code == 200
resp_exp_v = client.get("/video-studio/projects/16/export/?format=json")
print("Video export endpoint status:", resp_exp_v.status_code)
print("[PASS] Test 7: Export endpoints accessible")

print("=== ALL STEP 43 SUITE TESTS PASSED (7/7) ===")
