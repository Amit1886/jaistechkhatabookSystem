import os, sys, django
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
django.setup()

import inspect
import commerce.views
try:
    print(inspect.getsource(commerce.views.product_detail))
except Exception as e:
    print("Error getting product_detail:", e)
