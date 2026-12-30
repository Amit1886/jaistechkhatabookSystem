import hashlib
import json
import os
import tempfile
import zipfile
from datetime import datetime, timezone as dt_timezone

from django.core import serializers
from django.db.models import Q

from core_settings.models import CompanyBackupAuditLog, CompanySettings


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_media_relpath(raw_name: str) -> str | None:
    if not raw_name:
        return None
    norm = raw_name.replace("\\", "/").lstrip("/")
    if ".." in norm.split("/") or os.path.isabs(raw_name):
        return None
    return norm


def build_company_backup_archive(company: CompanySettings, user, tenant=None):
    """
    Create a company-scoped ZIP backup archive in a temporary file.
    Returns (tmp_zip_path, manifest_dict, archive_sha256, archive_size).
    """
    from khataapp.models import Party
    from commerce.models import Product, Quotation, Order, DeliveryChallan, Invoice, Payment
    from accounts.models import LedgerEntry

    owner = user
    allowlist = [
        ("core_settings.CompanySettings", CompanySettings.objects.filter(id=company.id)),
        ("khataapp.Party", Party.objects.filter(owner=owner) if owner else Party.objects.none()),
        ("commerce.Product", Product.objects.filter(owner=owner) if owner else Product.objects.none()),
        ("commerce.Quotation", Quotation.objects.filter(party__owner=owner) if owner else Quotation.objects.none()),
        ("commerce.Order", Order.objects.filter(owner=owner) if owner else Order.objects.none()),
        ("commerce.DeliveryChallan", DeliveryChallan.objects.filter(owner=owner) if owner else DeliveryChallan.objects.none()),
        ("commerce.Invoice", Invoice.objects.filter(order__owner=owner) if owner else Invoice.objects.none()),
        ("commerce.Payment", Payment.objects.filter(invoice__order__owner=owner) if owner else Payment.objects.none()),
        ("accounts.LedgerEntry", LedgerEntry.objects.filter(party__owner=owner) if owner else LedgerEntry.objects.none()),
    ]

    record_counts = {}
    checksums = {}
    included_modules = []

    fd, tmp_path = tempfile.mkstemp(prefix=f"billentra_backup_{company.id}_", suffix=".zip")
    os.close(fd)

    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for label, qs in allowlist:
                included_modules.append(label)
                record_counts[label] = qs.count()
                payload = serializers.serialize("json", qs).encode("utf-8")
                arc_name = f"data/{label.replace('.', '_')}.json"
                zf.writestr(arc_name, payload)
                checksums[arc_name] = _sha256_bytes(payload)

            # Safe company logo attachment if present
            logo = getattr(company, "logo", None)
            if logo and getattr(logo, "name", ""):
                rel = _safe_media_relpath(logo.name)
                if rel and hasattr(logo, "path") and os.path.isfile(logo.path):
                    with open(logo.path, "rb") as mf:
                        mbytes = mf.read()
                    arc_media = f"media/{rel}"
                    zf.writestr(arc_media, mbytes)
                    checksums[arc_media] = _sha256_bytes(mbytes)

            manifest = {
                "format_version": "1.0",
                "app_version": "billentra-erp",
                "company_id": company.id,
                "tenant_id": getattr(tenant, "id", None),
                "created_at": datetime.now(dt_timezone.utc).isoformat(),
                "modules": included_modules,
                "record_counts": record_counts,
                "checksums": checksums,
            }
            manifest_bytes = json.dumps(manifest, indent=2).encode("utf-8")
            zf.writestr("manifest.json", manifest_bytes)

        with open(tmp_path, "rb") as f:
            archive_sha256 = _sha256_bytes(f.read())
        archive_size = os.path.getsize(tmp_path)

        CompanyBackupAuditLog.objects.create(
            company=company,
            tenant=tenant,
            user=user,
            operation="export",
            status="success",
            checksum=archive_sha256,
            archive_size=archive_size,
        )
        return tmp_path, manifest, archive_sha256, archive_size
    except Exception as exc:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        CompanyBackupAuditLog.objects.create(
            company=company,
            tenant=tenant,
            user=user,
            operation="export",
            status="failed",
            failure_reason=str(exc)[:300],
        )
        raise


def validate_company_backup_archive(file_obj, company: CompanySettings) -> dict:
    """Validate uploaded ZIP backup: size, path traversal, manifest, company_id, and SHA-256."""
    import io
    raw = file_obj.read()
    if len(raw) > 25 * 1024 * 1024:
        return {"ok": False, "error": "Backup exceeds 25 MB limit."}
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw), "r")
    except zipfile.BadZipFile:
        return {"ok": False, "error": "Invalid or corrupted ZIP archive."}

    with zf:
        for name in zf.namelist():
            if ".." in name.replace("\\", "/").split("/") or name.startswith("/"):
                return {"ok": False, "error": "Unsafe archive path detected."}
        if "manifest.json" not in zf.namelist():
            return {"ok": False, "error": "Missing manifest.json."}
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            return {"ok": False, "error": "Malformed manifest.json."}

        if manifest.get("company_id") != company.id:
            return {"ok": False, "error": "Backup belongs to a different company."}

        for arc_name, expected_sha in (manifest.get("checksums") or {}).items():
            if arc_name not in zf.namelist():
                return {"ok": False, "error": f"Missing archive entry: {arc_name}"}
            actual_sha = _sha256_bytes(zf.read(arc_name))
            if actual_sha != expected_sha:
                return {"ok": False, "error": f"Checksum mismatch for {arc_name}"}

    return {"ok": True, "manifest": manifest, "raw": raw}


def restore_company_backup_archive(file_obj, company: CompanySettings, user, tenant=None) -> dict:
    """Atomically restore validated company-scoped JSON records."""
    import io
    from django.db import transaction

    val = validate_company_backup_archive(file_obj, company)
    if not val.get("ok"):
        CompanyBackupAuditLog.objects.create(
            company=company, tenant=tenant, user=user,
            operation="restore", status="failed", failure_reason=val.get("error", "")[:300],
        )
        return val

    raw = val["raw"]
    manifest = val["manifest"]
    restored_counts = {}
    try:
        with transaction.atomic():
            with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
                for label in manifest.get("modules", []):
                    if label == "core_settings.CompanySettings":
                        continue
                    arc_name = f"data/{label.replace('.', '_')}.json"
                    if arc_name not in zf.namelist():
                        continue
                    payload = zf.read(arc_name).decode("utf-8")
                    count = 0
                    for deserialized in serializers.deserialize("json", payload):
                        obj = deserialized.object
                        if hasattr(obj, "owner_id") and obj.owner_id != user.id:
                            raise ValueError("Cross-owner record rejected.")
                        deserialized.save()
                        count += 1
                    restored_counts[label] = count

        CompanyBackupAuditLog.objects.create(
            company=company, tenant=tenant, user=user,
            operation="restore", status="success", checksum=_sha256_bytes(raw), archive_size=len(raw),
        )
        return {"ok": True, "restored_counts": restored_counts, "manifest": manifest}
    except Exception as exc:
        CompanyBackupAuditLog.objects.create(
            company=company, tenant=tenant, user=user,
            operation="restore", status="failed", failure_reason=str(exc)[:300],
        )
        return {"ok": False, "error": f"Restore failed: {exc}"}
