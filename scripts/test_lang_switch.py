import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
User = get_user_model()
u = User.objects.filter(is_superuser=True).first()
c = Client()
c.force_login(u)

# Post to /i18n/setlang/ with language=hi
res = c.post('/i18n/setlang/', {'language': 'hi', 'next': '/dashboard/calendar/'})
print('setlang status:', res.status_code)
print('setlang location:', res.headers.get('Location'))
print('django_language cookie:', res.cookies.get('django_language'))
print('session language:', c.session.get('django_language'))

# Request /dashboard/calendar/
res2 = c.get('/dashboard/calendar/')
print('calendar status:', res2.status_code)
print('Content-Language:', res2.headers.get('Content-Language'))
content = res2.content.decode('utf-8')
print('Has selected hi in dropdown:', 'value="hi" selected' in content)
print('Has Hindi trans for Logout?:', 'लॉग आउट' in content or 'लॉगआउट' in content)
print('Has English Logout?:', 'Logout' in content)

