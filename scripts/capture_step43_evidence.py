"""
Step 43 Browser Screenshot Capture using Playwright
Renders Design Editor (ID 9) and Video Studio (ID 16) and captures high-res evidence.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from playwright.sync_api import sync_playwright

User = get_user_model()
shadab = User.objects.get(username="Shadab")

client = Client()
client.force_login(shadab)

# Fetch rendered HTMLs
resp_d9 = client.get("/studio/designs/9/editor/")
html_d9 = resp_d9.content.decode("utf-8", errors="ignore")

resp_v16 = client.get("/video-studio/projects/16/")
html_v16 = resp_v16.content.decode("utf-8", errors="ignore")

resp_vl = client.get("/video-studio/")
html_vl = resp_vl.content.decode("utf-8", errors="ignore")

evidence_dir = os.path.join(BASE_DIR, "artifacts", "step43_studio_evidence")
os.makedirs(evidence_dir, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900})

    # Screenshot 1: Design Editor
    page.set_content(html_d9)
    page.wait_for_timeout(1000)
    path_d9 = os.path.join(evidence_dir, "step43_design_editor_9.png")
    page.screenshot(path=path_d9, full_page=True)
    print(f"Captured Design Editor evidence: {path_d9}")

    # Screenshot 2: Video Studio Project 16
    page.set_content(html_v16)
    page.wait_for_timeout(1000)
    path_v16 = os.path.join(evidence_dir, "step43_video_studio_16.png")
    page.screenshot(path=path_v16, full_page=True)
    print(f"Captured Video Studio evidence: {path_v16}")

    # Screenshot 3: Video Studio Project List
    page.set_content(html_vl)
    page.wait_for_timeout(1000)
    path_vl = os.path.join(evidence_dir, "step43_video_studio_list.png")
    page.screenshot(path=path_vl, full_page=True)
    print(f"Captured Video Studio List evidence: {path_vl}")

    browser.close()

print("Browser capture complete.")

