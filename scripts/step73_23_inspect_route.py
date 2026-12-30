import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DESKTOP_MODE", "0")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "0")
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

import inspect
from django.urls import resolve

url = '/app/khata/customers/3/'
try:
    match = resolve(url)
    func = match.func
    view_name = getattr(func, '__name__', func.__class__.__name__)
    view_module = getattr(func, '__module__', '')
    print(f"URL: {url} -> match: {match.namespace}:{match.url_name} | {view_module}.{view_name} | kwargs: {match.kwargs}")
    source_file = inspect.getsourcefile(func)
    print(f"Source file: {source_file}")
except Exception as e:
    print(f"Resolve error for {url}: {e}")
