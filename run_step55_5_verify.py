import os
import sys
import json
import sqlite3
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
REPO_DIR = r"c:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, REPO_DIR)
django.setup()

from printer_config.models import PrinterConfig
from printer_config.services.layout_engine import route_device_output


def main():
    a4_pc = PrinterConfig(printer_type=PrinterConfig.PrinterType.A4)
    t80_pc = PrinterConfig(printer_type=PrinterConfig.PrinterType.THERMAL_80)
    t58_pc = PrinterConfig(printer_type=PrinterConfig.PrinterType.THERMAL_58)

    office = route_device_output("invoice", "office", printer_config=a4_pc)
    pos_80 = route_device_output("receipt", "pos", printer_config=t80_pc)
    self_58 = route_device_output("receipt", "selfcheckout", printer_config=t58_pc)
    mismatch = route_device_output("receipt", "pos", printer_config=a4_pc)
    missing = route_device_output("receipt", "pos", printer_config=None)

    conn = sqlite3.connect(os.path.join(REPO_DIR, "db.sqlite3"))
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()

    print("STEP55_5_RESULTS=" + json.dumps({
        "office_hardware_status": office["hardware_status"],
        "pos80_hardware_status": pos_80["hardware_status"],
        "self58_hardware_status": self_58["hardware_status"],
        "mismatch_rejected": mismatch["printer_mismatch_rejected"],
        "missing_printer_safe": missing["printer_configured"] is False and missing["paper_size"] == "thermal_80",
        "db_integrity": integrity,
    }, indent=2))


if __name__ == "__main__":
    main()
