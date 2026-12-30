import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()
from django.template import Context, Template
from django.contrib.auth import get_user_model
from types import SimpleNamespace

User = get_user_model()
u = User.objects.filter(username__icontains='shadab').first()

t = Template("{% load enterprise_navigation %}{% enterprise_navigation as nav %}{{ nav|length }}")
c = Context({'request': SimpleNamespace(user=u, path='/app/transactions/')})
out = t.render(c)
print('Enterprise navigation category count for Shadab:', out.strip())

