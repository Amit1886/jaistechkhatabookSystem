import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from commerce.models import Invoice, Order
print("Distinct Invoice statuses:", set(Invoice.objects.values_list("status", flat=True)))
print("Distinct Order statuses:", set(Order.objects.values_list("status", flat=True)))
print("Distinct Invoice gst_types:", set(Invoice.objects.values_list("gst_type", flat=True)))
