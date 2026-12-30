import os, sys, json
import django

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.urls import resolve, reverse
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.messages.middleware import MessageMiddleware

User = get_user_model()
rf = RequestFactory()

targets = [
    "/settings/",
    "/enterprise/enterprise-dashboard-hub",
    "/api/enterprise/dashboard/",
    "/settings/center/",
    "/billing/plan-management/",
    "/accounts/team-support/",
    "/settings/team-support-mapping/",
]

staff_user = User.objects.filter(is_staff=True).first() or User.objects.filter(is_superuser=True).first()
if not staff_user:
    staff_user = User.objects.first()

print(f"Auditing using user: {staff_user}")

for url in targets:
    print(f"\n--- URL: {url} ---")
    try:
        match = resolve(url)
        print(f"  Route name: {match.view_name}")
        print(f"  View func: {match.func}")
        print(f"  Args/Kwargs: {match.args}, {match.kwargs}")
        
        # Test request with auth
        req = rf.get(url)
        SessionMiddleware(lambda r: None).process_request(req)
        req.session.save()
        MessageMiddleware(lambda r: None).process_request(req)
        req.user = staff_user
        
        try:
            resp = match.func(req, *match.args, **match.kwargs)
            print(f"  Status (Authenticated): {resp.status_code}")
            if hasattr(resp, 'template_name'):
                print(f"  Template: {resp.template_name}")
            if hasattr(resp, 'content'):
                content = resp.content.decode('utf-8', errors='ignore')
                print(f"  Content length: {len(content)}")
        except Exception as e:
            print(f"  Execution error: {type(e).__name__}: {e}")
            
    except Exception as e:
        print(f"  Resolve error: {type(e).__name__}: {e}")

