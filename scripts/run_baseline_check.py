import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.core.management import call_command
from django.conf import settings
from django.db import connection

print("=" * 60)
print("PROJECT BASELINE AUDIT")
print("=" * 60)
print(f"Python Executable: {sys.executable}")
print(f"Python Version: {sys.version.split()[0]}")
print(f"Django Version: {django.get_version()}")
print(f"Settings Module: {os.environ.get('DJANGO_SETTINGS_MODULE')}")
print(f"Database Engine: {settings.DATABASES['default']['ENGINE']}")
print(f"Database Name: {settings.DATABASES['default']['NAME']}")

print("\n--- Running System Check ---")
try:
    call_command('check')
    print("System Check: SUCCESS (0 errors)")
except Exception as e:
    print(f"System Check Error: {e}")

