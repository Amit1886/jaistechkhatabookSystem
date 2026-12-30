import os
import sys
import json
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
AUD_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18C1_Audit_20261229_201207")
sys.path.insert(0, ROOT)
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"

import django
django.setup()

from content_studio.models import DesignTemplate, DesignProject
from printer_config.models import PrintTemplate

dt_count = DesignTemplate.objects.count()
dp_count = DesignProject.objects.count()
pt_list = list(PrintTemplate.objects.values("id", "name", "document_type", "design_project_id", "is_active"))

inventory = {
    "design_template_count": dt_count,
    "design_project_count": dp_count,
    "print_template_count": len(pt_list),
    "print_templates": pt_list[:30],
}
(AUD_DIR / "architecture_inventory.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
print(json.dumps({"dt_count": dt_count, "dp_count": dp_count, "pt_count": len(pt_list)}, indent=2))
