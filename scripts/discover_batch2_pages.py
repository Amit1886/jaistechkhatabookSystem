import os, sys, django
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.urls import resolve, reverse
from core.page_registry import page_registry
import inspect

pages = page_registry.all_pages()
remaining_pages = [p for p in pages if p.localization_status != 'ACCEPTED']

print(f"Total remaining non-ACCEPTED pages: {len(remaining_pages)}")
print("="*80)

for p in remaining_pages:
    try:
        url = reverse(p.url_name)
    except Exception as e:
        url = f"ERROR: {e}"
    
    view_func = "unknown"
    tpl_hints = []
    if not url.startswith("ERROR"):
        try:
            m = resolve(url)
            view_func = getattr(m.func, '__name__', str(m.func))
            lines = inspect.getsource(m.func)
            tpl_hints = [l.strip() for l in lines.splitlines() if '.html' in l or 'template_name' in l or 'render(' in l]
        except Exception as e:
            view_func = f"Resolve error: {e}"
            
    print(f"[{p.page_key}] Module: {p.module_key} | Status: {p.localization_status} | Title: {p.page_title}")
    print(f"  URL Name: {p.url_name} -> URL: {url}")
    print(f"  View: {view_func}")
    print(f"  Templates detected: {tpl_hints[:3]}")
    print("-" * 80)

