import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['DESKTOP_MODE'] = 'True'
os.environ['KP_APP_DATA_DIR'] = 'C:\\Users\\hp\\Pictures\\gethub project\\jaistechkhatabookSystem\\_appdata\\Billentra'
import django
django.setup()
from django.contrib.auth import get_user_model
User = get_user_model()
users = User.objects.all()
print(f"Total users: {users.count()}")
for u in users:
    print(f"  User: {u.username}, is_staff: {u.is_staff}, is_superuser: {u.is_superuser}")

# Create admin user if not exists
if not User.objects.filter(username='admin').exists():
    print("\nCreating admin user...")
    User.objects.create_superuser('admin', 'admin@example.com', 'admin')
    print("Admin user created")
else:
    print("\nAdmin user already exists")