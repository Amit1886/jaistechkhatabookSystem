import os
import sys
import json
import sqlite3
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
REPO_DIR = r"c:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, REPO_DIR)
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from printer_config.models import PrinterConfig, PrinterTestLog

User = get_user_model()


def main():
    admin = User.objects.get(username="admin")
    other = User.objects.exclude(id=admin.id).first()

    c = Client()
    c.force_login(admin)

    r_dev = c.get("/settings/print-devices/")
    r_ops = c.get("/settings/print-operations/")

    # Add disposable device
    c.post("/settings/print-devices/", {"action": "add", "model_name": "Step55.4 Test Thermal", "printer_type": "thermal_80", "connection_type": "usb"})
    dev = PrinterConfig.objects.filter(user=admin, model_name="Step55.4 Test Thermal").first()
    created_ok = dev is not None

    # Test connection -> honest NOT TESTED log
    if dev:
        c.post("/settings/print-devices/", {"action": "test_connection", "device_id": dev.id})
        log_ok = PrinterTestLog.objects.filter(printer=dev, result="failed").exists()
        # Tenant isolation: other user cannot see or test admin's device
        c_other = Client()
        c_other.force_login(other)
        other_html = c_other.get("/settings/print-devices/").content.decode("utf-8", errors="replace")
        isolated = "Step55.4 Test Thermal" not in other_html
        dev.delete()
    else:
        log_ok = False
        isolated = False

    conn = sqlite3.connect(os.path.join(REPO_DIR, "db.sqlite3"))
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()

    print("STEP55_4_RESULTS=" + json.dumps({
        "print_devices_200": r_dev.status_code == 200,
        "print_operations_200": r_ops.status_code == 200,
        "device_created": created_ok,
        "honest_test_log": log_ok,
        "tenant_isolated": isolated,
        "db_integrity": integrity,
    }, indent=2))


if __name__ == "__main__":
    main()
