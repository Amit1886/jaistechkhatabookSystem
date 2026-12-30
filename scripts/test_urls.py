import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.urls import reverse

print("invoice_view:", reverse("commerce:invoice_view", args=[1]))
print("order_detail:", reverse("commerce:order_detail", args=[1]))

