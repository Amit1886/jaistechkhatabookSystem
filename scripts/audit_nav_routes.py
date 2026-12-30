import os
import sys
import pathlib

root_dir = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

if os.name == "nt":
    os.environ.setdefault("DESKTOP_MODE", "1")
    os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from django.urls import reverse, resolve, NoReverseMatch
from core.templatetags.enterprise_navigation import NAVIGATION

print("--- AUDITING PRIMARY SIDEBAR NAVIGATION ROUTES ---")

audit_results = []
for cat_label, cat_icon, items in NAVIGATION:
    for item in items:
        label, target, feature, icon, staff_only = item
        route, _, query = target.partition("?")
        url = None
        status = "OK"
        view_func = None
        template_name = "Dynamic / Class / Unknown"
        try:
            if route.startswith("/"):
                url = route
            else:
                url = reverse(route)
            
            # Resolve view
            resolved = resolve(url.split("?")[0])
            view_func = resolved.func
            callback_repr = getattr(view_func, "__name__", str(view_func))
            if hasattr(view_func, "view_class"):
                callback_repr = view_func.view_class.__name__
                if hasattr(view_func.view_class, "template_name"):
                    template_name = view_func.view_class.template_name
        except NoReverseMatch as e:
            status = f"REVERSE_FAIL: {e}"
        except Exception as e:
            status = f"RESOLVE_FAIL: {e}"

        audit_results.append({
            "category": cat_label,
            "label": label,
            "target": target,
            "resolved_url": url,
            "callback": callback_repr if view_func else None,
            "template": template_name,
            "status": status,
        })

print(f"Total primary navigation items: {len(audit_results)}")
for r in audit_results:
    flag = "[OK]" if r["status"] == "OK" else "[ERR]"
    print(f"{flag} {r['category']} > {r['label']}: url={r['resolved_url']} (cb={r['callback']}, status={r['status']})")

import json
with open('scripts/sidebar_nav_audit.json', 'w', encoding='utf-8') as f:
    json.dump(audit_results, f, indent=2)
print("Saved to scripts/sidebar_nav_audit.json")

