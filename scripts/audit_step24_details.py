import os, sys, inspect
import django

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.urls import resolve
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

staff_user = User.objects.filter(is_staff=True).first() or User.objects.first()

for url in targets:
    match = resolve(url)
    func = match.func
    # unwrap if decorated
    orig_func = func
    while hasattr(orig_func, '__wrapped__'):
        orig_func = orig_func.__wrapped__
    
    file_path = inspect.getsourcefile(orig_func)
    line_no = inspect.getsourcelines(orig_func)[1] if file_path else "unknown"
    print(f"\nTarget: {url}")
    print(f"  Route: {match.view_name}")
    print(f"  Func: {orig_func.__name__} in {file_path}:{line_no}")
    
    req = rf.get(url)
    SessionMiddleware(lambda r: None).process_request(req)
    req.session.save()
    MessageMiddleware(lambda r: None).process_request(req)
    req.user = staff_user
    
    try:
        resp = func(req, *match.args, **match.kwargs)
        if hasattr(resp, 'render'):
            resp.render()
        template_names = getattr(resp, 'template_name', None)
        print(f"  Template: {template_names}")
        content = resp.content.decode('utf-8', errors='ignore')
        # Check design system classes
        has_ds_page = "ds-page" in content
        has_ds_card = "ds-card" in content
        has_ds_toolbar = "ds-toolbar" in content
        print(f"  Tokens: ds-page={has_ds_page}, ds-card={has_ds_card}, ds-toolbar={has_ds_toolbar}")
    except Exception as e:
        print(f"  Error invoking: {e}")

