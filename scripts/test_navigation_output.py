import os, sys, django
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()
from django.template import Context, Template
from django.test import RequestFactory
from django.contrib.auth import get_user_model
User = get_user_model()
u = User.objects.filter(is_superuser=True).first() or User.objects.get(id=1)
rf = RequestFactory()
req = rf.get('/accounts/dashboard/')
req.user = u
t = Template('{% load enterprise_navigation %}{% enterprise_navigation as nav %}{% for cat in nav %}{% if "Supplier" in cat.label %}{% for it in cat.items %}{{ it.label }}: {{ it.url }}\n{% endfor %}{% endif %}{% endfor %}')
out = t.render(Context({'request': req}))
print(out)
