import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
User = get_user_model()

from crm.views import CRMDashboardView

factory = RequestFactory()
user = User.objects.first()

if user:
    print(f"User: {user.username} (id={user.id}, is_superuser={user.is_superuser})")

    request = factory.get('/crm/dashboard/')
    request.user = user

    try:
        response = CRMDashboardView.as_view()(request)
        print(f"Response status: {response.status_code}")
        content = response.content.decode('utf-8')
        print(f"Content length: {len(content)}")

        if response.status_code == 200:
            # Check for error indicators
            if 'Traceback' in content:
                error_start = content.find('Traceback')
                print("Found traceback!")
                print(content[error_start:][:2000])
            else:
                print("Response OK - no traceback found")
                print(f"First 500 chars: {content[:500]}")
        else:
            print(f"Error response: {content[:1000]}")

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Exception: {e}")
else:
    print('No users found')
