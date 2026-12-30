import os
import sys
import subprocess

py = sys.executable
code_to_run = "import os, django; os.environ['DJANGO_SETTINGS_MODULE']='khatapro.settings'; django.setup(); from django.conf import settings; print('Backend:', settings.CHANNEL_LAYERS['default']['BACKEND'])"

# Test 1: Dev environment with DEBUG=True (InMemoryChannelLayer expected)
env1 = os.environ.copy()
env1['DEBUG'] = 'True'
p1 = subprocess.run([py, '-c', code_to_run], env=env1, capture_output=True, text=True)
print('Test 1 (Dev):', p1.returncode, p1.stdout.strip())

# Strong 60-char secret key with high entropy to satisfy production setting validation
STRONG_KEY = "c49e8a7f1b2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f"

# Test 2: Production environment with DEBUG=False and no REDIS_URL (ImproperlyConfigured expected)
env2 = os.environ.copy()
env2['DEBUG'] = 'False'
env2['DESKTOP_MODE'] = 'False'
env2['REDIS_URL'] = ''
env2['DJANGO_SECRET_KEY'] = STRONG_KEY
p2 = subprocess.run([py, '-c', code_to_run], env=env2, capture_output=True, text=True)
print('Test 2 (Prod missing REDIS): Exit code =', p2.returncode)
print('Test 2 ImproperlyConfigured violation:', 'Production Channel-Layer violation' in p2.stderr)

# Test 3: Production environment with valid REDIS_URL
env3 = os.environ.copy()
env3['DEBUG'] = 'False'
env3['DESKTOP_MODE'] = 'False'
env3['REDIS_URL'] = 'redis://127.0.0.1:6379/0'
env3['DJANGO_SECRET_KEY'] = STRONG_KEY
p3 = subprocess.run([py, '-c', code_to_run], env=env3, capture_output=True, text=True)
print('Test 3 (Prod with REDIS): Exit code =', p3.returncode)
print('Test 3 Output:', p3.stdout.strip())
