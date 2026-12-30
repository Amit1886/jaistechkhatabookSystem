import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from content_studio.models import DesignProject
from content_studio.studio_upload_service import import_design_json, upload_studio_asset

User = get_user_model()


class StudioJ6Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="j6_owner", email="j6@example.com", password="pw", is_superuser=True, is_staff=True)
        self.other = User.objects.create_user(username="j6_other", email="j6_other@example.com", password="pw")

    def test_png_jpeg_svg_uploads_and_malicious_or_unsupported_rejection(self):
        png = SimpleUploadedFile("logo.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, content_type="image/png")
        asset_png = upload_studio_asset(user=self.owner, uploaded_file=png)
        self.assertEqual(asset_png.owner_id, self.owner.id)

        jpg = SimpleUploadedFile("photo.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 32, content_type="image/jpeg")
        asset_jpg = upload_studio_asset(user=self.owner, uploaded_file=jpg)
        self.assertEqual(asset_jpg.owner_id, self.owner.id)

        svg = SimpleUploadedFile("icon.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>', content_type="image/svg+xml")
        asset_svg = upload_studio_asset(user=self.owner, uploaded_file=svg)
        self.assertEqual(asset_svg.owner_id, self.owner.id)

        bad_svg = SimpleUploadedFile("xss.svg", b'<svg><script>alert(1)</script></svg>', content_type="image/svg+xml")
        with self.assertRaises(ValidationError):
            upload_studio_asset(user=self.owner, uploaded_file=bad_svg)

        html_file = SimpleUploadedFile("doc.html", b"<h1>Hi</h1>", content_type="text/html")
        with self.assertRaises(ValidationError):
            upload_studio_asset(user=self.owner, uploaded_file=html_file)

        pdf_file = SimpleUploadedFile("doc.pdf", b"%PDF-1.4", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            upload_studio_asset(user=self.owner, uploaded_file=pdf_file)

    def test_design_json_import_duplicate_and_tenant_isolation(self):
        payload = json.dumps({
            "title": "JSON Imported Invoice",
            "width": 794,
            "height": 1123,
            "elements": [{"element_type": "text", "x": 10, "y": 10, "width": 200, "height": 30, "content": "{{company.name}}"}],
        })
        proj = import_design_json(user=self.owner, raw_json=payload)
        self.assertEqual(proj.owner_id, self.owner.id)
        self.assertEqual(proj.elements.count(), 1)

        with self.assertRaises(ValidationError):
            import_design_json(user=self.owner, raw_json="{invalid")

        # Duplicate via existing DesignProjectDuplicateView
        self.client.force_login(self.owner)
        dup_resp = self.client.post(reverse("content_studio:design_duplicate", args=[proj.id]))
        self.assertIn(dup_resp.status_code, (200, 302))
        self.assertGreaterEqual(DesignProject.objects.filter(owner=self.owner).count(), 2)

        # Cross-tenant duplicate denied
        self.client.force_login(self.other)
        deny_dup = self.client.post(reverse("content_studio:design_duplicate", args=[proj.id]))
        self.assertIn(deny_dup.status_code, (302, 403, 404))
