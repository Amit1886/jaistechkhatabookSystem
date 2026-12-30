import django
django.setup()

from django.template import Context, Template
from django.contrib.auth import get_user_model

u = get_user_model().objects.filter(is_superuser=True).first()
t = Template('{% load enterprise_navigation %}{% enterprise_navigation as nav %}{% for c in nav %}{% if c.label == "Inventory" %}{% for item in c.items %}{{ item.label }} -> {{ item.url }} ({{ item.icon }})\n{% endfor %}{% endif %}{% endfor %}')
res = t.render(Context({'request': type('Req', (), {'user': u, 'path': '/'})()}))
print("Inventory Menu Items:")
print(res)

