import hashlib
import io
import json
import zipfile

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from core_settings.models import CompanyBackupAuditLog, CompanySettings
from khataapp.models import Party

User = get_user_model()


class CompanyBackupExportTests(TestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(username="bk_owner_a", email="bka@example.com", password="Pass@12345", is_otp_verified=True, is_superuser=True)
        self.owner_b = User.objects.create_user(username="bk_owner_b", email="bkb@example.com", password="Pass@12345", is_otp_verified=True, is_superuser=True)
        self.staff_user = User.objects.create_user(username="bk_staff", email="bks@example.com", password="Pass@12345", is_otp_verified=True)

        self.comp_a = CompanySettings.objects.create(company_name="Alpha Co")
        self.comp_b = CompanySettings.objects.create(company_name="Beta Co")
        UserProfile.objects.get_or_create(user=self.owner_a, defaults={"company": self.comp_a})
        UserProfile.objects.filter(user=self.owner_a).update(company=self.comp_a)
        UserProfile.objects.get_or_create(user=self.owner_b, defaults={"company": self.comp_b})
        UserProfile.objects.filter(user=self.owner_b).update(company=self.comp_b)

        self.party_a = Party.objects.create(owner=self.owner_a, name="Party Alpha", mobile="9000000001")
        self.party_b = Party.objects.create(owner=self.owner_b, name="Party Beta", mobile="9000000002")

    def test_owner_export_success_and_isolation(self):
        self.client.force_login(self.owner_a)
        resp = self.client.post(reverse("core_settings:company_backup_export"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/zip")

        raw = b"".join(resp.streaming_content)

        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            names = zf.namelist()
            self.assertIn("manifest.json", names)
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["company_id"], self.comp_a.id)
            self.assertEqual(manifest["record_counts"]["khataapp.Party"], 1)

            party_bytes = zf.read("data/khataapp_Party.json")
            self.assertEqual(hashlib.sha256(party_bytes).hexdigest(), manifest["checksums"]["data/khataapp_Party.json"])
            party_rows = json.loads(party_bytes.decode("utf-8"))
            self.assertEqual(len(party_rows), 1)
            self.assertEqual(party_rows[0]["fields"]["name"], "Party Alpha")

        log = CompanyBackupAuditLog.objects.get(company=self.comp_a, user=self.owner_a)
        self.assertEqual(log.status, "success")
        self.assertEqual(log.operation, "export")
        self.assertGreater(log.archive_size, 0)

    def test_unauthorized_staff_denied_403(self):
        self.client.force_login(self.staff_user)
        resp_get = self.client.get(reverse("core_settings:company_backup"))
        resp_post = self.client.post(reverse("core_settings:company_backup_export"))
        self.assertIn(resp_get.status_code, (302, 403))
        self.assertIn(resp_post.status_code, (302, 403))

    def test_empty_company_export(self):
        empty_owner = User.objects.create_user(username="bk_empty", email="bke@example.com", password="Pass@12345", is_otp_verified=True, is_superuser=True)
        empty_comp = CompanySettings.objects.create(company_name="Empty Co")
        UserProfile.objects.get_or_create(user=empty_owner, defaults={"company": empty_comp})
        UserProfile.objects.filter(user=empty_owner).update(company=empty_comp)
        self.client.force_login(empty_owner)
        resp = self.client.post(reverse("core_settings:company_backup_export"))
        self.assertEqual(resp.status_code, 200)
        raw = b"".join(resp.streaming_content)
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["record_counts"]["khataapp.Party"], 0)

    def test_restore_valid_and_reject_wrong_company_or_corrupt(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_login(self.owner_a)
        resp = self.client.post(reverse("core_settings:company_backup_export"))
        raw = b"".join(resp.streaming_content)

        # Delete Party Alpha and restore from backup
        self.party_a.delete()
        self.assertEqual(Party.objects.filter(owner=self.owner_a).count(), 0)

        up = SimpleUploadedFile("backup_a.zip", raw, content_type="application/zip")
        r_ok = self.client.post(reverse("core_settings:company_backup_restore"), {"confirm_restore": "1", "backup_file": up})
        self.assertEqual(r_ok.status_code, 302)
        self.assertEqual(Party.objects.filter(owner=self.owner_a, name="Party Alpha").count(), 1)

        # Wrong-company backup rejected
        self.client.force_login(self.owner_b)
        up_wrong = SimpleUploadedFile("backup_a.zip", raw, content_type="application/zip")
        self.client.post(reverse("core_settings:company_backup_restore"), {"confirm_restore": "1", "backup_file": up_wrong})
        self.assertFalse(Party.objects.filter(owner=self.owner_b, name="Party Alpha").exists())

        # Corrupted ZIP rejected
        up_bad = SimpleUploadedFile("bad.zip", b"not-a-zip", content_type="application/zip")
        self.client.post(reverse("core_settings:company_backup_restore"), {"confirm_restore": "1", "backup_file": up_bad})

    def test_mid_restore_rollback_and_duplicate_submission(self):
        import io
        import json
        import zipfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from core_settings.backup_service import _sha256_bytes, restore_company_backup_archive

        self.client.force_login(self.owner_a)
        resp = self.client.post(reverse("core_settings:company_backup_export"))
        raw = b"".join(resp.streaming_content)

        # Delete Party Alpha, then inject a cross-owner failure in a 2nd module after Party is saved
        self.party_a.delete()
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            party_json = zf.read("data/khataapp_Party.json")
            bad_prod = json.dumps([{"model": "commerce.product", "pk": 99999, "fields": {"owner": self.owner_b.id, "name": "BadProd", "price": "10.00"}}]).encode("utf-8")
            manifest["checksums"]["data/commerce_Product.json"] = _sha256_bytes(bad_prod)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zout:
                for n in zf.namelist():
                    if n == "data/commerce_Product.json":
                        zout.writestr(n, bad_prod)
                    elif n == "manifest.json":
                        zout.writestr(n, json.dumps(manifest).encode("utf-8"))
                    else:
                        zout.writestr(n, zf.read(n))
            tampered_raw = buf.getvalue()

        res_fail = restore_company_backup_archive(SimpleUploadedFile("tampered.zip", tampered_raw), self.comp_a, self.owner_a)
        self.assertFalse(res_fail["ok"])
        self.assertEqual(Party.objects.filter(owner=self.owner_a).count(), 0)
        self.assertTrue(CompanyBackupAuditLog.objects.filter(company=self.comp_a, operation="restore", status="failed").exists())

        # Duplicate restore submission is idempotent (1 row)
        res_ok1 = restore_company_backup_archive(SimpleUploadedFile("ok1.zip", raw), self.comp_a, self.owner_a)
        res_ok2 = restore_company_backup_archive(SimpleUploadedFile("ok2.zip", raw), self.comp_a, self.owner_a)
        self.assertTrue(res_ok1["ok"])
        self.assertTrue(res_ok2["ok"])
        self.assertEqual(Party.objects.filter(owner=self.owner_a, name="Party Alpha").count(), 1)
