import os, sys, django
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model

c = Client()
shadab = get_user_model().objects.get(username="Shadab")
c.force_login(shadab)

r1 = c.get("/transactions/3/360/?type=payment")
print("Payment 360 status:", r1.status_code, "Redirect:", r1.get("Location"))
print("Chain in Payment 360 content:", "Interactive Sequential Transaction Chain" in r1.content.decode())

r2 = c.get("/transactions/3/360/?type=invoice")
print("Invoice 360 status:", r2.status_code, "Redirect:", r2.get("Location"))
print("Product in Invoice 360 content:", "/commerce/products/4/" in r2.content.decode(), "Potato Chips in content:", "Potato Chips" in r2.content.decode())
if not ("/commerce/products/4/" in r2.content.decode()):
    print("Sample content around products:")
    lines = [l for l in r2.content.decode().splitlines() if "product" in l.lower() or "chips" in l.lower()]
    for l in lines[:5]:
        print("  ", l.strip())
