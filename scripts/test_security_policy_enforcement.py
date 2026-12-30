import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from reports.models import ScheduledReportDelivery
from reports.views import scheduled_delivery_toggle_view

User = get_user_model()
factory = RequestFactory()

print("======================================================================")
print("SECURITY & MANDATORY POLICY ENFORCEMENT TEST")
print("======================================================================")

admin_user = User.objects.filter(is_superuser=True).first()
regular_user = User.objects.filter(is_staff=False, is_superuser=False).first()

if not regular_user:
    regular_user = User.objects.create_user(username="test_regular_staff_sec", password="password123")
    created_regular = True
else:
    created_regular = False

print(f"Admin User: {admin_user.username} (Staff: {admin_user.is_staff}, Superuser: {admin_user.is_superuser})")
print(f"Regular User: {regular_user.username} (Staff: {regular_user.is_staff}, Superuser: {regular_user.is_superuser})")

# 1. Create a Mandatory schedule owned by regular_user
mandatory_sched = ScheduledReportDelivery.objects.create(
    owner=regular_user,
    name="Mandatory Policy Test",
    policy_mode=ScheduledReportDelivery.PolicyMode.MANDATORY,
    is_active=True,
    enforced_roles="ACCOUNTANT",
    mandatory_enforced_by=admin_user,
)
print(f"Created Mandatory Schedule #{mandatory_sched.id}: is_active={mandatory_sched.is_active}")

# 2. Regular user attempts to deactivate/pause mandatory schedule
req = factory.get(f"/reports/delivery/schedules/{mandatory_sched.id}/toggle/")
req.user = regular_user
# attach messages storage
setattr(req, "session", {})
setattr(req, "_messages", FallbackStorage(req))

resp = scheduled_delivery_toggle_view(req, mandatory_sched.id)
mandatory_sched.refresh_from_db()
print(f"Regular User Toggle Attempt -> is_active is still: {mandatory_sched.is_active} (Expected: True)")
assert mandatory_sched.is_active is True, "Security Violation: Regular user was able to deactivate a mandatory schedule!"

# 3. Admin user toggles mandatory schedule
req_admin = factory.get(f"/reports/delivery/schedules/{mandatory_sched.id}/toggle/")
req_admin.user = admin_user
setattr(req_admin, "session", {})
setattr(req_admin, "_messages", FallbackStorage(req_admin))

# Temporarily set owner to admin for view lookup check
mandatory_sched.owner = admin_user
mandatory_sched.save()
resp_admin = scheduled_delivery_toggle_view(req_admin, mandatory_sched.id)
mandatory_sched.refresh_from_db()
print(f"Admin User Toggle Attempt -> is_active is now: {mandatory_sched.is_active} (Expected: False)")
assert mandatory_sched.is_active is False, "Admin should be permitted to toggle mandatory schedule"

# Cleanup
mandatory_sched.delete()
if created_regular:
    regular_user.delete()
print("\n[ALL SECURITY & MANDATORY POLICY TESTS PASSED!]")

