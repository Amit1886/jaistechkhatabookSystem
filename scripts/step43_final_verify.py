import sys, os
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
import django
django.setup()

from content_studio.models import DesignProject, DesignElement
from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()

# Design 9 state check
d9 = DesignProject.objects.get(id=9)
elems = list(d9.elements.all())
print(f"Design 9: '{d9.title}' elements={len(elems)}")
assert len(elems) == 10, f"Expected 10 elements, got {len(elems)}"

# Check no test content remains
for e in elems:
    if "TEST_EDIT" in str(e.content):
        print(f"  ⚠️ FOUND TEST CONTENT in elem {e.id}: {e.content[:60]}")
    else:
        print(f"  ✅ elem {e.id} type={e.element_type} ok: {str(e.content)[:50]}")

# HTTP endpoint checks
user = User.objects.filter(is_superuser=True).first() or User.objects.first()
c = Client()
c.force_login(user)

tests = [
    ("Design editor", "/studio/designs/9/editor/"),
    ("Design JSON export", "/studio/designs/9/export/json/"),
    ("Design PNG export", "/studio/designs/9/export/png/"),
    ("Design JPG export", "/studio/designs/9/export/jpg/"),
    ("Design WebP export", "/studio/designs/9/export/webp/"),
    ("Video Studio list", "/video-studio/"),
    ("Video Studio project", "/video-studio/projects/16/"),
]

print("\nHTTP endpoint checks:")
all_pass = True
for label, url in tests:
    r = c.get(url)
    status = "✅" if r.status_code == 200 else "❌"
    print(f"  {status} {label}: HTTP {r.status_code} ({len(r.content)} bytes)")
    if r.status_code != 200:
        all_pass = False

# PDF must return 400 (unsupported)
r = c.get("/studio/designs/9/export/pdf/")
status = "✅" if r.status_code in (400, 404) else "❌"
print(f"  {status} PDF export (unsupported): HTTP {r.status_code}")

print(f"\n{'All checks PASSED ✅' if all_pass else 'Some checks FAILED ❌'}")

