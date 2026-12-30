import os
import sys
import json
from pathlib import Path

ROOT = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
EV_DIR = Path(r"C:\Users\hp\AppData\Local\Temp\Billentra_J18C2_Evidence_20261229_201537")
sys.path.insert(0, ROOT)
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"

import django
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db.models import Sum

from content_studio.models import DesignTemplate, DesignProject, DesignElement, DesignVersion
from content_studio.unified_assignment import (
    ALL_ASSIGNMENT_TARGETS,
    validate_assignment_target,
    get_assignment_status,
    assign_design_to_target,
    unassign_design_from_target,
)
from printer_config.models import PrintTemplate
from orders.models import Order

User = get_user_model()


def snapshot():
    return {
        "dt_count": DesignTemplate.objects.count(),
        "dp_count": DesignProject.objects.count(),
        "de_count": DesignElement.objects.count(),
        "dv_count": DesignVersion.objects.count(),
        "pt_count": PrintTemplate.objects.count(),
        "order_count": Order.objects.count(),
        "order_total": str(Order.objects.aggregate(s=Sum("total_amount"))["s"] or 0),
    }


def main():
    before = snapshot()
    admin_user = User.objects.filter(is_superuser=True).first()
    other_user = User.objects.exclude(id=admin_user.id).filter(is_staff=False, is_superuser=False).first()

    # Disposable project
    proj = DesignProject.objects.create(owner=admin_user, title="[J18C2 Disposable]")
    try:
        # 1. Validate all 14 targets
        target_results = {}
        for t in ALL_ASSIGNMENT_TARGETS:
            v = validate_assignment_target(t, user=admin_user)
            st = get_assignment_status(t, user=admin_user)
            target_results[t] = {"validate": v["success"], "status": st["status"], "type": st["target_type"]}

        # 2. Channel assign/unassign + ecommerce alias
        pos_assign = assign_design_to_target("pos", proj.id, user=admin_user)
        pos_unassign = unassign_design_from_target("pos", user=admin_user)
        sf_assign = assign_design_to_target("storefront", proj.id, user=admin_user)
        ecom_status = get_assignment_status("ecommerce", user=admin_user)
        sf_unassign = unassign_design_from_target("storefront", user=admin_user)

        # 3. Security checks
        anon_rejected = False
        try:
            assign_design_to_target("pos", proj.id, user=AnonymousUser())
        except PermissionError:
            anon_rejected = True

        invalid_target_rejected = False
        try:
            validate_assignment_target("nonexistent_target", user=admin_user)
        except ValueError:
            invalid_target_rejected = True

        missing_proj = assign_design_to_target("pos", 999999, user=admin_user)

        cross_tenant_rejected = "SKIPPED_NO_NONSTAFF_USER"
        if other_user:
            try:
                assign_design_to_target("pos", proj.id, user=other_user)
                cross_tenant_rejected = False
            except PermissionError:
                cross_tenant_rejected = True
    finally:
        proj.delete()

    after = snapshot()
    report = {
        "targets_count": len(ALL_ASSIGNMENT_TARGETS),
        "target_results": target_results,
        "pos_assign": pos_assign["success"],
        "pos_unassign": pos_unassign["success"],
        "storefront_assign": sf_assign["success"],
        "ecommerce_alias_matches_storefront": ecom_status.get("assigned_project_id") == proj.id,
        "storefront_unassign": sf_unassign["success"],
        "anon_rejected": anon_rejected,
        "invalid_target_rejected": invalid_target_rejected,
        "missing_proj_rejected": not missing_proj["success"],
        "cross_tenant_rejected": cross_tenant_rejected,
        "integrity_unchanged": (before == after),
        "before": before,
        "after": after,
    }
    (EV_DIR / "j18c2_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
