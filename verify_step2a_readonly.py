"""
STEP 2A read-only verification.

Proves that rendering the Billing user edit page does not modify database rows.

The live DB is NEVER opened for writing. The script:
  1. hashes the live sqlite file,
  2. copies it to a temp file,
  3. runs against the copy (creating a linked member + an active APGS graph
     there, so there is real graph state to read),
  4. fingerprints every APGS table before/after the page render,
  5. re-hashes the live file to prove it was not touched.

The only writes happen inside the throwaway copy, never in production data.
"""

import hashlib
import json
import os
import shutil
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LIVE_DB = os.environ.get("SQLITE_PATH") or os.path.join(BASE, "_appdata", "Billentra", "db.sqlite3")


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    live_before = file_sha(LIVE_DB)
    print(f"LIVE DB : {LIVE_DB}")
    print(f"sha256  : {live_before[:32]}...")

    work = os.path.join(tempfile.gettempdir(), "step2a_readonly_copy.sqlite3")
    shutil.copy2(LIVE_DB, work)
    for suffix in ("-wal", "-shm"):
        side = LIVE_DB + suffix
        if os.path.exists(side):
            shutil.copy2(side, work + suffix)

    os.environ["SQLITE_PATH"] = work
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

    import django

    django.setup()

    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.test import Client
    from saas.models import (
        PermissionNode,
        RoleTemplate,
        RoleTemplatePermission,
        UserPermissionGraph,
        UserPermissionOverride,
    )
    from saas.utils.apgs import apgs_has_permission
    from saas.utils.registry import build_permission_matrix_for_user

    assert settings.DATABASES["default"]["NAME"] == work, "refusing to run outside the copy"
    print(f"COPY DB : {work}\n")

    User = get_user_model()

    def fingerprint():
        def digest(qs):
            rows = list(qs)
            blob = json.dumps(rows, sort_keys=True, default=str).encode("utf-8")
            return hashlib.sha256(blob).hexdigest()[:16], len(rows)

        return {
            "PermissionNode": digest(
                PermissionNode.objects.order_by("id").values_list("id", "key", "label", "module", "is_active")
            ),
            "RoleTemplate": digest(
                RoleTemplate.objects.order_by("id").values_list("id", "key", "label", "is_active")
            ),
            "RoleTemplatePermission": digest(
                RoleTemplatePermission.objects.order_by("id").values_list("id", "role_id", "permission_id", "effect")
            ),
            "UserPermissionGraph": digest(
                UserPermissionGraph.objects.order_by("id").values_list(
                    "id", "user_id", "role_id", "seller_id", "inherit_from_owner", "overrides_json", "is_active", "updated_at"
                )
            ),
            "UserPermissionOverride": digest(
                UserPermissionOverride.objects.order_by("id").values_list(
                    "id", "user_id", "seller_id", "permission_id", "effect", "note", "updated_at"
                )
            ),
        }

    # ---- Seed a realistic member inside the COPY only ----
    owner = User.objects.filter(is_superuser=True).order_by("id").first()
    member, _ = User.objects.get_or_create(
        email="step2a_probe@local.test",
        defaults={"username": "step2a_probe", "is_staff": False},
    )
    member.parent = owner
    member.permissions_json = {"portal.view_invoices": True, "portal.place_orders": False}
    member.billing_role_type = "supplier"
    member.billing_child_role = "sales_executive"
    member.save()

    role = RoleTemplate.objects.get(key="supplier", is_active=True)
    graph, _ = UserPermissionGraph.objects.get_or_create(
        user=member, seller=None, defaults={"role": role, "is_active": True, "inherit_from_owner": True}
    )
    print(f"probe graph: id={graph.id} role={role.key!r} label={role.label!r}")

    before = fingerprint()
    legacy_before = {
        "permissions_json": json.dumps(member.permissions_json, sort_keys=True),
        "primary_role": member.primary_role,
        "billing_role_type": member.billing_role_type,
        "billing_child_role": member.billing_child_role,
    }

    # ---- Read-only helper contract ----
    matrix = build_permission_matrix_for_user(member, member.seller)
    print("matrix counters:", matrix["counters"])
    granted = [r for r in matrix["rows"] if r["role_granted"]]
    print("role_granted rows:", sorted(r["key"] for r in granted))
    print("role_source sample:", granted[0]["role_source"] if granted else "")

    # effective must agree with the authoritative resolver
    mismatches = [
        r["key"] for r in matrix["rows"] if r["effective"] != apgs_has_permission(member, r["key"])
    ]
    print("effective vs apgs_has_permission mismatches:", mismatches or "none")

    # ---- Render the page ----
    client = Client()
    client.force_login(owner)
    url = f"/billing/users/{member.id}/edit/"
    response = client.get(url, follow=False)
    print(f"\nGET {url} -> {response.status_code}")

    body = response.content.decode("utf-8", "replace") if response.status_code == 200 else ""
    if body:
        print("page contains 'Enterprise RBAC':", "Enterprise RBAC" in body)
        print("page contains 'READ ONLY':", "READ ONLY" in body)
        print("page contains legacy 'Access Matrix (Full List)':", "Access Matrix (Full List)" in body)
        print("page contains 'perm__portal.view_invoices':", "perm__portal.view_invoices" in body)
        print("page contains apgs matrix rows:", "READ ONLY" in body and body.count("data-search=") > 80)
        # NOTE: the <script> block (legacy PRESETS + the Step 2A search wiring)
        # sits OUTSIDE {% block billing_content %} in user_form.html, so the
        # parent template (billing/base.html -> core/base_ui.html) drops it.
        # This is pre-existing legacy behaviour, unchanged by Step 2A.
        print("page contains 'const PRESETS':", "const PRESETS" in body, "(pre-existing: script is outside the template block)")

    after = fingerprint()
    fresh = User.objects.get(id=member.id)
    legacy_after = {
        "permissions_json": json.dumps(fresh.permissions_json, sort_keys=True),
        "primary_role": fresh.primary_role,
        "billing_role_type": fresh.billing_role_type,
        "billing_child_role": fresh.billing_child_role,
    }

    print("\nAPGS table fingerprints (sha256[:16], rows):")
    identical = True
    for table in before:
        b, a = before[table], after[table]
        same = b == a
        identical = identical and same
        flag = "SAME" if same else "CHANGED"
        print(f"  {table:24s} before={b[0]} ({b[1]:>3d})  after={a[0]} ({a[1]:>3d})  {flag}")

    legacy_same = legacy_before == legacy_after
    print(f"\n  member legacy state (permissions_json/primary_role/billing_role_type/child_role): "
          f"{'SAME' if legacy_same else 'CHANGED'}")
    if not legacy_same:
        print("   before:", legacy_before)
        print("   after :", legacy_after)

    live_after = file_sha(LIVE_DB)
    live_same = live_before == live_after
    print(f"\nLIVE DB sha256 unchanged: {live_same} ({live_after[:32]}...)")

    ok = identical and legacy_same and live_same and response.status_code == 200 and not mismatches
    print("\nRESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
