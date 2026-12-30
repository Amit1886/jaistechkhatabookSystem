import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['DESKTOP_MODE'] = 'True'
os.environ['KP_APP_DATA_DIR'] = 'C:\\Users\\hp\\Pictures\\gethub project\\jaistechkhatabookSystem\\_appdata\\Billentra'
import django
django.setup()
from crm.models import Pipeline, Deal, CustomerProfile

print("Pipeline count (active):", Pipeline.objects.filter(is_active=True).count())
print("Pipeline total:", Pipeline.objects.count())
print("Deal count:", Deal.objects.count())
print("CustomerProfile count:", CustomerProfile.objects.count())

# Check if there's any data
print("\nActive Pipelines:")
for p in Pipeline.objects.filter(is_active=True)[:5]:
    print(f"  {p.name}")

print("\nRecent Deals:")
for d in Deal.objects.select_related("stage", "pipeline").order_by("-created_at")[:10]:
    print(f"  {d.title} - {d.stage.name if d.stage else 'No stage'}")

print("\nCustomers:")
for c in CustomerProfile.objects.select_related("user").order_by("-id")[:8]:
    print(f"  {c.user.username}")