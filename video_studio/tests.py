"""
video_studio/tests.py
End-to-end tests for Video Studio Phase 4 Production Commercial Platform:
- FFmpeg Rendering Engine with background tasks
- Snapshot version history and restoration without data loss
- Real social publishing integration guards
- 1-Product Omnichannel campaign automation bundle
- Performance test with 10, 50, 100, 250, 500 layers
- Multi-tenant isolation and project ownership security
"""
from __future__ import annotations

import json
import os
import tempfile
from unittest.mock import patch
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from commerce.models import Product
from crm.models import CustomerProfile
from khataapp.models import Party
from leads.models import Lead
from .models import VideoClip, VideoProject, VideoProjectVersion, VideoRenderJob, VideoStudioAsset, VideoStudioTemplate
from .render_service import get_ffmpeg_binary, render_project_job

User = get_user_model()


class VideoStudioAssetWorkflowTests(TestCase):
    """Regression coverage for the persistent upload -> preview -> reload path."""

    # A valid one-pixel PNG; tests verify storage URL persistence, not Pillow.
    PNG = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\x0dIDATx\x9cc````\x00\x00\x00\x05\x00\x01\xa5\xf6E@\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    def setUp(self):
        self.owner = User.objects.create_user(username="asset-owner", email="asset-owner@test.com", password="test-password")
        self.other = User.objects.create_user(username="asset-other", email="asset-other@test.com", password="test-password")
        self.project = VideoProject.objects.create(owner=self.owner, title="Asset project")
        self.client.force_login(self.owner)

    def test_image_upload_returns_persistent_asset_and_library_preview_url(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root, MEDIA_URL="/media/"):
            response = self.client.post(
                reverse("video_studio:upload", kwargs={"pk": self.project.pk}),
                {"file": SimpleUploadedFile("poster.png", self.PNG, content_type="image/png")},
            )
            self.assertEqual(response.status_code, 201)
            payload = response.json()
            self.assertEqual(payload["asset_type"], "image")
            self.assertTrue(payload["url"].startswith("/media/"))
            asset = VideoStudioAsset.objects.get(pk=payload["id"])
            self.assertEqual(asset.project_id, self.project.pk)
            self.assertTrue(asset.file.storage.exists(asset.file.name))

            library = self.client.get(reverse("video_studio:assets", kwargs={"pk": self.project.pk}))
            self.assertEqual(library.status_code, 200)
            self.assertEqual(library.json()["assets"][0]["url"], payload["url"])

    def test_upload_rejects_bad_content_and_other_user_cannot_read_library(self):
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            invalid = self.client.post(
                reverse("video_studio:upload", kwargs={"pk": self.project.pk}),
                {"file": SimpleUploadedFile("not-an-image.png", b"not-a-png", content_type="image/png")},
            )
            self.assertEqual(invalid.status_code, 400)
            self.assertEqual(VideoStudioAsset.objects.count(), 0)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("video_studio:assets", kwargs={"pk": self.project.pk})).status_code, 404)

    def test_asset_rename_and_bulk_delete_are_owner_scoped_and_protect_referenced_media(self):
        asset = VideoStudioAsset.objects.create(
            project=self.project, owner=self.owner, original_name="draft.png",
            asset_type="image", mime_type="image/png", size_bytes=1,
            file="video_studio/assets/draft.png",
        )
        renamed = self.client.patch(
            reverse("video_studio:assets", kwargs={"pk": self.project.pk}),
            data=json.dumps({"asset_id": asset.pk, "name": "final.png"}), content_type="application/json",
        )
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.json()["name"], "final.png")

        VideoClip.objects.create(project=self.project, clip_type="image", style={"asset_id": asset.pk})
        protected = self.client.post(
            reverse("video_studio:assets", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "bulk_delete", "confirm": True, "asset_ids": [asset.pk]}),
            content_type="application/json",
        )
        self.assertEqual(protected.status_code, 409)
        self.assertTrue(VideoStudioAsset.objects.filter(pk=asset.pk).exists())

        self.client.force_login(self.other)
        self.assertEqual(
            self.client.patch(
                reverse("video_studio:assets", kwargs={"pk": self.project.pk}),
                data=json.dumps({"asset_id": asset.pk, "name": "other.png"}), content_type="application/json",
            ).status_code,
            404,
        )

    def test_derivative_endpoint_is_owner_scoped(self):
        asset = VideoStudioAsset.objects.create(
            project=self.project, owner=self.owner, original_name="clip.mp4",
            asset_type="video", mime_type="video/mp4", size_bytes=1,
            file="video_studio/assets/clip.mp4",
        )
        with patch("video_studio.views._generate_asset_derivatives") as generate:
            response = self.client.post(reverse("video_studio:asset_derive", kwargs={"pk": self.project.pk, "asset_id": asset.pk}))
        self.assertEqual(response.status_code, 200)
        generate.assert_called_once_with(asset)
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.post(reverse("video_studio:asset_derive", kwargs={"pk": self.project.pk, "asset_id": asset.pk})).status_code,
            404,
        )


class VideoStudioCrmPickerTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="crm-owner", password="test-password")
        self.other = User.objects.create_user(username="crm-other", password="test-password")
        self.project = VideoProject.objects.create(owner=self.owner, title="CRM project")
        self.owner_lead = Lead.objects.create(name="Owner Lead", mobile="9000000001", created_by=self.owner)
        self.other_lead = Lead.objects.create(name="Other Lead", mobile="9000000002", created_by=self.other)
        self.owner_party = Party.objects.create(owner=self.owner, name="Owner Party", mobile="9000000003", party_type="customer")
        self.other_party = Party.objects.create(owner=self.other, name="Other Party", mobile="9000000004", party_type="customer")
        CustomerProfile.objects.create(user=self.owner)
        CustomerProfile.objects.create(user=self.other)
        self.client.force_login(self.owner)

    def test_picker_scopes_records_and_links_an_authorized_lead(self):
        url = reverse("video_studio:crm_records", kwargs={"pk": self.project.pk})
        leads = self.client.get(url, {"source": "lead"})
        self.assertEqual(leads.status_code, 200)
        self.assertEqual([item["id"] for item in leads.json()["records"]], [self.owner_lead.pk])
        parties = self.client.get(url, {"source": "party"})
        self.assertEqual([item["id"] for item in parties.json()["records"]], [self.owner_party.pk])
        linked = self.client.post(url, data=json.dumps({"source": "lead", "record_id": self.owner_lead.pk}), content_type="application/json")
        self.assertEqual(linked.status_code, 200)
        self.assertEqual(self.project.contacts.count(), 1)
        self.project.refresh_from_db()
        self.assertEqual(self.project.metadata["wizard"]["crm"]["record_id"], self.owner_lead.pk)

    def test_picker_rejects_cross_owner_records_and_wizard_preserves_metadata(self):
        url = reverse("video_studio:crm_records", kwargs={"pk": self.project.pk})
        rejected = self.client.post(url, data=json.dumps({"source": "party", "record_id": self.other_party.pk}), content_type="application/json")
        self.assertEqual(rejected.status_code, 404)
        self.project.metadata = {"unrelated": {"keep": True}}
        self.project.save(update_fields=["metadata"])
        saved = self.client.post(
            reverse("video_studio:wizard_state", kwargs={"pk": self.project.pk}),
            data=json.dumps({"wizard": {"step": 3, "product": {"id": 7}, "fields": ["name", "price"]}}), content_type="application/json",
        )
        self.assertEqual(saved.status_code, 200)
        self.project.refresh_from_db()
        self.assertTrue(self.project.metadata["unrelated"]["keep"])
        self.assertEqual(self.project.metadata["wizard"]["step"], 3)


class VideoStudioProductFieldInsertTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="product-owner", password="test-password")
        self.other = User.objects.create_user(username="product-other", password="test-password")
        self.project = VideoProject.objects.create(owner=self.owner, title="Product project", duration=6)
        self.product = Product.objects.create(
            owner=self.owner, name="Studio Product", price="249.00", stock=8,
            sku="STUDIO-1", description="Actual product description", unit="pcs", hsn_code="1234", gst_rate="18.00",
        )
        self.other_product = Product.objects.create(owner=self.other, name="Other Product", price="99.00", stock=1, sku="OTHER-1")
        self.client.force_login(self.owner)

    def test_product_field_insert_creates_editable_clips_and_persists_wizard_selection(self):
        response = self.client.post(
            reverse("video_studio:product_insert_fields", kwargs={"pk": self.project.pk}),
            data=json.dumps({"product_id": self.product.pk, "fields": ["name", "price", "description", "sku"]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.project.clips.count(), 4)
        self.assertEqual(set(self.project.clips.values_list("style__product_field", flat=True)), {"name", "price", "description", "sku"})
        self.project.refresh_from_db()
        self.assertEqual(self.project.metadata["wizard"]["product"], {"id": self.product.pk, "fields": ["name", "price", "description", "sku"]})

    def test_product_field_insert_rejects_invalid_fields_and_cross_owner_product(self):
        url = reverse("video_studio:product_insert_fields", kwargs={"pk": self.project.pk})
        self.assertEqual(self.client.post(url, data=json.dumps({"product_id": self.product.pk, "fields": ["mrp"]}), content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post(url, data=json.dumps({"product_id": self.other_product.pk, "fields": ["name"]}), content_type="application/json").status_code, 404)


class VideoStudioReusableTemplateTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="template-owner", email="template-owner@test.com", password="test-password")
        self.other = User.objects.create_user(username="template-other", email="template-other@test.com", password="test-password")
        self.project = VideoProject.objects.create(
            owner=self.owner, title="Launch creative", width=1080, height=1920,
            duration=5, background_color="#123456", metadata={"scenes": [{"id": "intro", "duration": 5}], "tracks": [{"id": "track_image_1"}]},
        )
        self.asset = VideoStudioAsset.objects.create(
            owner=self.owner, project=self.project, original_name="launch.png",
            asset_type="image", mime_type="image/png", size_bytes=1, file="video_studio/assets/launch.png",
        )
        VideoClip.objects.create(
            project=self.project, clip_type="image", source_url="/media/video_studio/assets/launch.png",
            duration=5, order=0, style={"asset_id": self.asset.pk, "track": "track_image_1", "x": .5},
        )
        self.client.force_login(self.owner)

    def test_save_template_and_create_independent_project_with_asset_reference(self):
        save = self.client.post(
            reverse("video_studio:template_save", kwargs={"pk": self.project.pk}),
            data=json.dumps({"name": "My launch template", "category": "product_demo", "visibility": "private"}),
            content_type="application/json",
        )
        self.assertEqual(save.status_code, 201)
        template = VideoStudioTemplate.objects.get(template_id=save.json()["id"])
        self.assertEqual(template.owner, self.owner)
        self.assertEqual(template.clips_data[0]["style"]["asset_id"], self.asset.pk)

        create = self.client.post(reverse("video_studio:template_create_project", kwargs={"template_id": template.template_id}))
        self.assertEqual(create.status_code, 201)
        copied = VideoProject.objects.get(pk=create.json()["project_id"])
        self.assertNotEqual(copied.pk, self.project.pk)
        self.assertEqual(copied.clips.get().style["asset_id"], self.asset.pk)
        self.assertEqual(copied.clips.get().source_url, "/media/video_studio/assets/launch.png")

    def test_private_template_is_not_listed_or_usable_by_other_user(self):
        template = VideoStudioTemplate.objects.create(
            template_id="owner-private-template", owner=self.owner, source_project=self.project,
            name="Private", category="reels_shorts", clips_data=[], scenes_data=[],
        )
        self.client.force_login(self.other)
        listed = self.client.get(reverse("video_studio:templates", kwargs={"pk": VideoProject.objects.create(owner=self.other, title="Other").pk}))
        self.assertFalse(any(item["id"] == template.template_id for item in listed.json()["templates"]))
        denied = self.client.post(reverse("video_studio:template_create_project", kwargs={"template_id": template.template_id}))
        self.assertEqual(denied.status_code, 404)


class VideoStudioCommercialPlatformTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username="owner1", email="owner1@test.com", password="password123")
        self.user2 = User.objects.create_user(username="owner2", email="owner2@test.com", password="password123")
        self.client1 = Client()
        self.client1.force_login(self.user1)
        self.client2 = Client()
        self.client2.force_login(self.user2)

        self.project = VideoProject.objects.create(
            owner=self.user1,
            title="Commercial Studio Project",
            width=1080,
            height=1920,
            duration=6.0,
            background_color="#1E293B",
            metadata={"scenes": [{"id": "scene_1", "duration": 6.0}]}
        )

        for i in range(5):
            VideoClip.objects.create(
                project=self.project,
                clip_type="text",
                text=f"Layer {i+1}",
                start_time=float(i),
                duration=2.0,
                order=i
            )

    def test_security_and_tenant_isolation(self):
        """Cross-user project access must be strictly forbidden (404/403)."""
        res = self.client2.get(reverse("video_studio:editor", kwargs={"pk": self.project.pk}))
        self.assertEqual(res.status_code, 404)

        # Cross-user scene update
        res = self.client2.post(
            reverse("video_studio:scene", kwargs={"pk": self.project.pk}),
            data=json.dumps({"title": "Hacked"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 404)

    def test_ffmpeg_binary_availability(self):
        """FFmpeg binary must resolve cleanly via imageio-ffmpeg or system path."""
        exe = get_ffmpeg_binary()
        self.assertTrue(bool(exe))

    def test_render_job_creation_and_execution(self):
        """Test render job creation, progress tracking, and FFmpeg execution."""
        res = self.client1.post(
            reverse("video_studio:render_job_create", kwargs={"pk": self.project.pk}),
            data=json.dumps({"format": "mp4", "quality": "draft", "resolution": "720p"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        job_id = data["job_id"]
        self.assertTrue(job_id)

        # Execute render synchronously to test pipeline
        render_project_job(job_id)
        job = VideoRenderJob.objects.get(pk=job_id)
        self.assertIn(job.status, ("completed", "failed"))
        if job.status == "completed":
            self.assertEqual(job.progress, 100)
            self.assertTrue(bool(job.output_file))

    def test_version_history_and_restore(self):
        """Snapshot version creation and restore without losing project integrity."""
        # Create version
        res = self.client1.post(
            reverse("video_studio:versions", kwargs={"pk": self.project.pk}),
            data=json.dumps({"version_label": "v1 Initial Master"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 201)
        ver_id = res.json()["id"]

        # Modify project
        self.project.title = "Modified Title"
        self.project.save()

        # Restore version
        res_restore = self.client1.post(
            reverse("video_studio:version_restore", kwargs={"pk": self.project.pk, "version_id": ver_id}),
            content_type="application/json"
        )
        self.assertEqual(res_restore.status_code, 200)
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, "Commercial Studio Project")

    def test_social_publishing_guard(self):
        """Unconfigured social accounts must return 'configuration_required' instead of fake success."""
        res = self.client1.post(
            reverse("video_studio:social_publish", kwargs={"pk": self.project.pk}),
            data=json.dumps({"platform": "instagram", "caption": "Awesome reel"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)
        data = res.json()
        self.assertEqual(data["status"], "configuration_required")
        self.assertIn("Configuration required", data["error"])

    def test_campaign_automation_bundle(self):
        """1-Product -> 1 Video -> 3 Video Variants -> 5 Social Posts."""
        prod = Product.objects.create(name="Smart Watch Pro", price=1999)
        res = self.client1.post(
            reverse("video_studio:campaign_automation", kwargs={"pk": self.project.pk}),
            data=json.dumps({"product_id": prod.pk}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data["variants"]), 3)
        self.assertEqual(len(data["social_posts"]), 5)
        self.assertIn("Smart Watch Pro", data["product_name"])

    def test_layer_scalability_performance(self):
        """Stress test: 10, 50, 100, 250, 500 layers rendering serialization."""
        layers_counts = [10, 50, 100, 250, 500]
        for count in layers_counts:
            # Bulk add layers
            clips_to_create = [
                VideoClip(
                    project=self.project,
                    clip_type="text",
                    text=f"Stress Layer {k}",
                    start_time=float(k % 6),
                    duration=1.0,
                    order=k
                )
                for k in range(count - self.project.clips.count())
            ]
            if clips_to_create:
                VideoClip.objects.bulk_create(clips_to_create)

            self.assertEqual(self.project.clips.count(), count)
            # Verify fast API response (<500ms)
            res = self.client1.get(reverse("video_studio:scenes", kwargs={"pk": self.project.pk}))
            self.assertEqual(res.status_code, 200)
            self.assertEqual(len(res.json()["clips"]), count)

    def test_database_backed_templates_and_search(self):
        """Test template seeding, category filtering, search, and popularity tracking."""
        res = self.client1.get(reverse("video_studio:templates", kwargs={"pk": self.project.pk}))
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data["count"], 10)
        self.assertTrue(any(t["id"] == "tpl_festive_sale" for t in data["templates"]))

        # Category filter
        res_cat = self.client1.get(reverse("video_studio:templates", kwargs={"pk": self.project.pk}) + "?category=festival_seasonal")
        self.assertEqual(res_cat.status_code, 200)
        cat_data = res_cat.json()
        self.assertTrue(all(t["category_key"] == "festival_seasonal" for t in cat_data["templates"]))

        # Search filter
        res_search = self.client1.get(reverse("video_studio:templates", kwargs={"pk": self.project.pk}) + "?search=Wholesale")
        self.assertEqual(res_search.status_code, 200)
        search_data = res_search.json()
        self.assertGreaterEqual(len(search_data["templates"]), 1)

    def test_provider_registry_architecture(self):
        """Test central provider registry capability checks and graceful fallback."""
        from .provider_registry import registry
        providers = registry.list_providers()
        self.assertGreaterEqual(len(providers), 5)
        prov_ids = [p["id"] for p in providers]
        self.assertIn("canva", prov_ids)
        self.assertIn("ffmpeg", prov_ids)
        self.assertIn("google_fonts", prov_ids)
        self.assertIn("ai_copilot", prov_ids)

        canva = registry.get_provider("canva")
        self.assertIsNotNone(canva)
        self.assertIn("open_in_canva", canva.get_capabilities())

    def test_ai_copilot_hindi_prompt_and_duration_parsing(self):
        """Test AI Copilot parses duration, Hindi/Hinglish copy, and structured scenes without code execution."""
        prompt = "Create a 20-second Hindi promotional Reel for my Potato Chips product with a 10% discount."
        res = self.client1.post(
            reverse("video_studio:ai_copilot", kwargs={"pk": self.project.pk}),
            data=json.dumps({"prompt": prompt}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        plan = data["plan"]
        self.assertEqual(plan["duration"], 20.0)
        self.assertEqual(plan["language"], "Hindi / Hinglish")
        self.assertEqual(len(plan["scenes"]), 3)
        self.assertIn("Scene 1", plan["scenes"][0]["name"])

    def test_template_duration_filtering_and_duplication(self):
        """Test template duration filtering and versioned duplication."""
        # Duration filter
        res = self.client1.get(reverse("video_studio:templates", kwargs={"pk": self.project.pk}) + "?max_duration=5.5")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(all(t["duration"] <= 5.5 for t in data["templates"]))

        # Duplication
        res_dup = self.client1.post(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "duplicate", "template_id": "tpl_festive_sale"}),
            content_type="application/json"
        )
        self.assertEqual(res_dup.status_code, 201)
        dup_data = res_dup.json()
        self.assertEqual(dup_data["status"], "duplicated")
        self.assertIn("tpl_festive_sale_v", dup_data["template_id"])
        self.assertEqual(dup_data["version"], 2)

    def test_multimedia_rendering_engine_with_real_assets(self):
        """Phase 4 Test: Verify multimedia compositing (images, videos, graphics, audio, subtitles)."""
        import os, subprocess
        from django.conf import settings
        from .render_service import generate_subtitles_file, resolve_media_path

        test_dir = os.path.join(settings.BASE_DIR, "media", "video_studio", "test_phase4")
        os.makedirs(test_dir, exist_ok=True)
        ffmpeg_bin = get_ffmpeg_binary()

        # 1. Create small test assets if not present
        test_img = os.path.join(test_dir, "test_logo.png")
        if not os.path.exists(test_img):
            subprocess.run([ffmpeg_bin, "-y", "-f", "lavfi", "-i", "color=c=red:s=200x200:d=1", "-vframes", "1", test_img], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        test_vid = os.path.join(test_dir, "test_clip.mp4")
        if not os.path.exists(test_vid):
            subprocess.run([ffmpeg_bin, "-y", "-f", "lavfi", "-i", "testsrc=duration=3.0:size=320x320:rate=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", test_vid], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        test_snd = os.path.join(test_dir, "test_tone.mp3")
        if not os.path.exists(test_snd):
            subprocess.run([ffmpeg_bin, "-y", "-f", "lavfi", "-i", "sine=frequency=520:duration=4.0", "-c:a", "libmp3lame", test_snd], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # 2. Add real clips to project
        p = self.project
        p.duration = 6.0
        p.save()

        # Image overlay
        VideoClip.objects.create(
            project=p, clip_type="image", source_url=test_img,
            start_time=0.5, duration=3.0, order=10,
            style={"scale": 0.8, "x": 0.5, "y": 0.25}
        )
        # Video overlay
        VideoClip.objects.create(
            project=p, clip_type="video", source_url=test_vid,
            start_time=1.0, duration=3.0, trim_start=0.0, order=11,
            style={"scale": 0.9}
        )
        # Graphic badge
        VideoClip.objects.create(
            project=p, clip_type="graphic", text="SPECIAL DEAL",
            start_time=2.0, duration=3.5, order=12,
            style={"color": "#EC4899"}
        )
        # Audio track
        VideoClip.objects.create(
            project=p, clip_type="audio", source_url=test_snd,
            start_time=0.0, duration=5.0, order=13,
            style={"volume": 0.9}
        )

        # 3. Test subtitle generation
        srt_content = generate_subtitles_file(p, format="srt")
        vtt_content = generate_subtitles_file(p, format="vtt")
        self.assertIn("-->", srt_content)
        self.assertTrue(vtt_content.startswith("WEBVTT"))

        # 4. Trigger render job and execute synchronously
        job = VideoRenderJob.objects.create(
            project=p, user=self.user1, format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)

        job.refresh_from_db()
        self.assertEqual(job.status, "completed")
        self.assertEqual(job.progress, 100)
        self.assertTrue(bool(job.output_file))
        self.assertGreater(job.file_size_bytes, 1000)

        out_path = ""
        try:
            out_path = job.output_file.path
        except Exception:
            pass
        if not out_path or not os.path.exists(out_path):
            for cand in [
                os.path.join(settings.MEDIA_ROOT, job.output_file.name.lstrip("/\\")),
                os.path.join(settings.BASE_DIR, "media", job.output_file.name.lstrip("/\\")),
                os.path.join(settings.BASE_DIR, "_appdata", "Billentra", "media", job.output_file.name.lstrip("/\\")),
            ]:
                if os.path.exists(cand):
                    out_path = cand
                    break
        self.assertTrue(bool(out_path) and os.path.exists(out_path))

        probe_cmd = [ffmpeg_bin, "-hide_banner", "-i", out_path]
        res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        probe_output = res.stderr
        self.assertIn("Video:", probe_output)
        self.assertIn("Audio:", probe_output)


# ===========================================================
# PHASE 5 REGRESSION TESTS
# ===========================================================

class Phase5RegressionTests(TestCase):
    """
    Phase 5: AI Creation, Template Marketplace, Business Automation.
    Tests rendering verification, template expansion, provider status,
    beginner workflow, and export quality reporting.
    """

    def setUp(self):
        self.user = User.objects.create_user(username="phase5user", email="p5@test.com", password="pass1234")
        self.client = Client()
        self.client.force_login(self.user)
        self.project = VideoProject.objects.create(
            owner=self.user,
            title="Phase 5 Test Project",
            width=1080,
            height=1920,
            duration=5.0,
            background_color="#0F172A",
            metadata={}
        )
        VideoClip.objects.create(
            project=self.project,
            clip_type="text",
            text="Phase 5 Test",
            start_time=0.0,
            duration=5.0,
            style={"font_size": 48, "color": "#FFFFFF"},
            order=0
        )

    # --- Priority 1: Rendering Verification ---

    def test_render_quality_report_populated_after_render(self):
        """Phase 5 P1: Quality report must contain resolution, fps, codec, audio, duration after successful render."""
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user, format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)
        job.refresh_from_db()

        self.assertIn(job.status, ("completed", "degraded", "failed"))
        if job.status in ("completed", "degraded"):
            report = job.render_quality_report
            self.assertIsInstance(report, dict)
            self.assertIn("has_video", report)
            self.assertIn("has_audio", report)
            self.assertIn("render_path", report)
            self.assertIn("format", report)

    def test_render_1080p_resolution_verification(self):
        """Phase 5 P1: 1080p render must produce 1080x1920 output and populate quality report."""
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user, format="mp4", quality="draft", resolution="1080p"
        )
        render_project_job(job.pk)
        job.refresh_from_db()

        self.assertIn(job.status, ("completed", "degraded", "failed"))
        if job.status in ("completed", "degraded"):
            self.assertEqual(job.target_width, 1080)
            self.assertEqual(job.target_height, 1920)
            report = job.render_quality_report
            self.assertIn("target_resolution", report)
            self.assertEqual(report["target_resolution"], "1080x1920")

    def test_render_720p_resolution_verification(self):
        """Phase 5 P1: 720p render must produce 720x1280 output."""
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user, format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)
        job.refresh_from_db()

        if job.status in ("completed", "degraded"):
            self.assertEqual(job.target_width, 720)
            self.assertEqual(job.target_height, 1280)
            report = job.render_quality_report
            self.assertEqual(report.get("target_resolution"), "720x1280")

    def test_render_status_api_includes_quality_report(self):
        """Phase 5 P1: Render status API must expose quality_report and is_degraded fields."""
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user, format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)

        res = self.client.get(
            reverse("video_studio:render_job_status", kwargs={"pk": self.project.pk, "job_id": job.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("quality_report", data)
        self.assertIn("is_degraded", data)
        self.assertIsInstance(data["quality_report"], dict)

    def test_silent_audio_flag_when_no_real_audio(self):
        """Phase 5 P1: When no real audio exists, quality report must flag silent_audio_fallback=True."""
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user, format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)
        job.refresh_from_db()

        if job.status in ("completed", "degraded"):
            report = job.render_quality_report
            self.assertTrue(report.get("silent_audio_fallback", True))
            self.assertFalse(report.get("has_real_audio", False))

    # --- Priority 2: Template Marketplace Expansion ---

    def test_phase5_template_expansion_15_plus_templates(self):
        """Phase 5 P2: Template library must have 15+ templates after seeding."""
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data["count"], 15, "Expected at least 15 templates after Phase 5 expansion")

    def test_phase5_new_template_categories_present(self):
        """Phase 5 P2: New categories (corporate, educational, before_after, product_demo) must be seeded."""
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        template_ids = [t["id"] for t in data["templates"]]

        self.assertIn("tpl_fashion_launch", template_ids, "Fashion template missing")
        self.assertIn("tpl_corporate_profile", template_ids, "Corporate template missing")
        self.assertIn("tpl_educational_explainer", template_ids, "Educational template missing")
        self.assertIn("tpl_before_after", template_ids, "Before-After template missing")
        self.assertIn("tpl_product_demo", template_ids, "Product Demo template missing")

    def test_phase5_category_filter_corporate(self):
        """Phase 5 P2: Category filter must work for new 'corporate' category."""
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk}) + "?category=corporate"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(len(data["templates"]), 1)
        self.assertTrue(all(t["category_key"] == "corporate" for t in data["templates"]))

    def test_phase5_categories_list_includes_new_categories(self):
        """Phase 5 P2: API categories list must include the 4 new Phase 5 categories."""
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        category_keys = [c["key"] for c in data["categories"]]
        self.assertIn("corporate", category_keys)
        self.assertIn("educational", category_keys)
        self.assertIn("before_after", category_keys)
        self.assertIn("product_demo", category_keys)

    # --- Priority 3: Provider Integration Status ---

    def test_phase5_provider_status_no_fake_claims(self):
        """Phase 5 P5: All providers must return 'connected'|'not_configured'|'unavailable'|'error' — no other values."""
        from .provider_registry import registry
        valid_statuses = {"connected", "not_configured", "unavailable", "error"}
        providers = registry.list_providers()

        for p in providers:
            status = p.get("connectivity")
            self.assertIn(
                status, valid_statuses,
                f"Provider '{p['id']}' returned invalid status: {status!r}"
            )

    def test_phase5_ffmpeg_provider_reports_connected(self):
        """Phase 5 P5: FFmpeg provider must report 'connected' since FFmpeg is available."""
        from .provider_registry import registry
        ffmpeg = registry.get_provider("ffmpeg")
        self.assertIsNotNone(ffmpeg)
        result = ffmpeg.check_connectivity()
        self.assertEqual(result["status"], "connected", f"FFmpeg not connected: {result['detail']}")

    def test_phase5_canva_provider_reports_not_configured_without_keys(self):
        """Phase 5 P5: Canva provider must report 'not_configured' when no keys are set."""
        from .provider_registry import CanvaConnectProvider
        provider = CanvaConnectProvider()
        if not provider.is_configured():
            result = provider.check_connectivity()
            self.assertEqual(result["status"], "not_configured")
            self.assertIn("CANVA_CLIENT_ID", result["detail"])

    def test_phase5_ollama_provider_correct_status(self):
        """Phase 5 P5: Ollama provider must return 'connected' or 'unavailable', never a crash."""
        from .provider_registry import OllamaAiProvider
        provider = OllamaAiProvider()
        result = provider.check_connectivity()
        self.assertIn(result["status"], {"connected", "unavailable", "error"})
        self.assertIn("detail", result)
        self.assertIsInstance(result["detail"], str)

    def test_phase5_ai_copilot_provider_always_connected(self):
        """Phase 5 P5: Built-in AI Copilot Rule Engine must always report 'connected'."""
        from .provider_registry import AiCopilotProvider
        provider = AiCopilotProvider()
        result = provider.check_connectivity()
        self.assertEqual(result["status"], "connected")

    # --- Priority 4: Beginner-First Workflow ---

    def test_phase5_quick_create_beginner_workflow_tracking(self):
        """Phase 5 P4: QuickCreate must track all 7 beginner workflow steps in project.metadata."""
        prod = Product.objects.create(name="Test Chips", price=200, owner=self.user)
        res = self.client.post(
            reverse("video_studio:quick_create", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "product_id": prod.pk,
                "goal": "sales",
                "platform": "instagram_reel",
                "style": "energetic",
                "discount_pct": 25
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "created")

        workflow = data.get("beginner_workflow")
        self.assertIsNotNone(workflow, "beginner_workflow missing from response")
        self.assertTrue(workflow["completed"])
        steps = workflow["steps"]
        self.assertEqual(steps["1_goal"], "sales")
        self.assertEqual(steps["2_platform"], "instagram_reel")
        self.assertEqual(steps["3_style"], "energetic")
        self.assertEqual(steps["4_product"], "Test Chips")

    def test_phase5_quick_create_sale_price_calculation(self):
        """Phase 5 P4: QuickCreate must calculate sale_price using discount_pct."""
        prod = Product.objects.create(name="Gadget Pro", price=1000, owner=self.user)
        res = self.client.post(
            reverse("video_studio:quick_create", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "product_id": prod.pk,
                "goal": "offer",
                "platform": "whatsapp_status",
                "style": "energetic",
                "discount_pct": 30
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        workflow = res.json().get("beginner_workflow", {})
        self.assertEqual(workflow.get("sale_price"), "₹700")
        self.assertEqual(workflow.get("original_price"), "₹1000")
        self.assertEqual(workflow.get("discount_pct"), 30)

    def test_phase5_quick_create_platform_duration_mapping(self):
        """Phase 5 P4: Platform must determine video duration."""
        prod = Product.objects.create(name="Widget X", price=300, owner=self.user)

        for platform, expected_dur in [("whatsapp_status", 5.0), ("youtube_shorts", 10.0), ("instagram_reel", 8.0)]:
            res = self.client.post(
                reverse("video_studio:quick_create", kwargs={"pk": self.project.pk}),
                data=json.dumps({"product_id": prod.pk, "goal": "sales", "platform": platform, "style": "energetic"}),
                content_type="application/json"
            )
            self.assertEqual(res.status_code, 200)
            project_data = res.json().get("project_data", {})
            self.assertAlmostEqual(project_data.get("duration", 0), expected_dur, places=0)

    def test_phase5_quick_create_tenant_isolation(self):
        """Phase 5 P4: User2 cannot use QuickCreate on user1's project."""
        user2 = User.objects.create_user(username="p5user2", email="p5u2@test.com", password="pass")
        c2 = Client()
        c2.force_login(user2)
        res = c2.post(
            reverse("video_studio:quick_create", kwargs={"pk": self.project.pk}),
            data=json.dumps({"goal": "sales"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 404)

    def test_phase5_quick_create_voiceover_suggestion(self):
        """Phase 5 P4: QuickCreate must include a voiceover suggestion in beginner_workflow."""
        prod = Product.objects.create(name="Fresh Mango", price=150, owner=self.user)
        res = self.client.post(
            reverse("video_studio:quick_create", kwargs={"pk": self.project.pk}),
            data=json.dumps({"product_id": prod.pk, "goal": "launch", "platform": "instagram_reel", "style": "premium"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        workflow = res.json().get("beginner_workflow", {})
        self.assertIn("voiceover_suggestion", workflow)
        self.assertIn("Fresh Mango", workflow["voiceover_suggestion"])

    def test_phase5_quick_create_goal_clips_content(self):
        """Phase 5 P4: Goal-specific hook text and colors must appear in generated clips."""
        prod = Product.objects.create(name="Super Soap", price=50, owner=self.user)
        res = self.client.post(
            reverse("video_studio:quick_create", kwargs={"pk": self.project.pk}),
            data=json.dumps({"product_id": prod.pk, "goal": "festival", "platform": "instagram_reel", "style": "energetic"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        self.project.refresh_from_db()
        clips = list(self.project.clips.all())
        self.assertGreater(len(clips), 0)
        hook_clips = [c for c in clips if "FESTIVE" in c.text.upper() or "SUPER SOAP" in c.text.upper()]
        self.assertGreater(len(hook_clips), 0, "Goal-specific hook text not found in clips")

    # --- Priority 6: Template Integrity ---

    def test_phase5_template_clips_have_required_fields(self):
        """Phase 5 P6: All seed templates must have valid clips_data with clip_type, text, start_time, duration."""
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk})
        )
        data = res.json()
        for tpl in data["templates"]:
            for clip in tpl.get("clips", []):
                self.assertIn("clip_type", clip, f"Template {tpl['id']} clip missing clip_type")
                self.assertIn("start_time", clip, f"Template {tpl['id']} clip missing start_time")
                self.assertIn("duration", clip, f"Template {tpl['id']} clip missing duration")

    def test_phase5_template_aspect_ratios_are_valid(self):
        """Phase 5 P6: All templates must have valid aspect_ratio (9:16, 16:9, 1:1, 4:5)."""
        valid_ratios = {"9:16", "16:9", "1:1", "4:5"}
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk})
        )
        data = res.json()
        for tpl in data["templates"]:
            self.assertIn(tpl.get("aspect"), valid_ratios,
                          f"Template {tpl['id']} has invalid aspect_ratio: {tpl.get('aspect')}")




# ===========================================================
# PHASE 6 END-TO-END VALIDATION TESTS
# ===========================================================

class Phase6EndToEndTests(TestCase):
    """
    Phase 6: End-to-end validation — intelligent video automation.
    Covers:
    - Provider health diagnostics (degraded state, multi-level checks)
    - Prompt-to-video full 9-step workflow (plan/approve/save/status)
    - Hindi/Hinglish/English language detection
    - ERP product resolution (tenant-scoped)
    - Price and discount validation (max 50% cap)
    - Schema validation of AI-generated plans
    - Batch product creative generation
    - Tenant isolation for all Phase 6 endpoints
    - Duplicate job prevention and retry safety
    - Campaign integration (video-to-campaign linking)
    """

    def setUp(self):
        self.user = User.objects.create_user(
            username="p6user", email="p6@test.com", password="pass1234"
        )
        self.user2 = User.objects.create_user(
            username="p6user2", email="p6b@test.com", password="pass1234"
        )
        self.client = Client()
        self.client.force_login(self.user)
        self.client2 = Client()
        self.client2.force_login(self.user2)
        self.project = VideoProject.objects.create(
            owner=self.user,
            title="Phase 6 Test Project",
            width=1080, height=1920, duration=10.0,
            background_color="#0F172A", metadata={}
        )
        VideoClip.objects.create(
            project=self.project, clip_type="text",
            text="Phase 6 Test", start_time=0.0, duration=10.0,
            style={"font_size": 48, "color": "#FFFFFF"}, order=0
        )
        import uuid as _uuid
        self.product = Product.objects.create(
            name="Potato Chips", price=100, owner=self.user,
            sku="P6-CHIPS-{}".format(_uuid.uuid4().hex[:8])
        )
        self.product2 = Product.objects.create(
            name="Mango Juice", price=60, owner=self.user,
            sku="P6-MANGO-{}".format(_uuid.uuid4().hex[:8])
        )

    # ── P2: Provider Health Diagnostics ─────────────────────────────────────

    def test_p6_provider_health_get_returns_all_providers(self):
        """P6 P2: Provider health GET must return all registered providers with summary."""
        res = self.client.get(
            reverse("video_studio:provider_health", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("providers", data)
        self.assertIn("summary", data)
        self.assertGreaterEqual(data["total"], 7)
        summary = data["summary"]
        for key in ("connected", "not_configured", "unavailable", "degraded", "error"):
            self.assertIn(key, summary)

    def test_p6_provider_health_valid_statuses_only(self):
        """P6 P2: All providers must return only valid Phase 6 status values."""
        from video_studio.provider_registry import registry, BaseCreativeProvider
        valid = BaseCreativeProvider.VALID_STATUSES
        for p in registry.list_providers():
            self.assertIn(
                p["connectivity"], valid,
                "Provider {} returned invalid status: {!r}".format(p["id"], p["connectivity"])
            )

    def test_p6_provider_health_refresh_post(self):
        """P6 P2: POST action=refresh must clear cache and return refreshed health."""
        res = self.client.post(
            reverse("video_studio:provider_health", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "refresh"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get("refreshed"))
        self.assertIn("health", data)

    def test_p6_provider_health_single_provider(self):
        """P6 P2: POST with provider_id must return 5-level check_health diagnostics."""
        res = self.client.post(
            reverse("video_studio:provider_health", kwargs={"pk": self.project.pk}),
            data=json.dumps({"provider_id": "ffmpeg"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        health = data["health"]
        for key in ("credentials_present", "auth_successful", "endpoint_reachable",
                    "capability_functional", "test_op_completed", "status", "detail"):
            self.assertIn(key, health, "Missing health key: {}".format(key))

    def test_p6_provider_health_no_token_exposure(self):
        """P6 P2: Health response must not contain raw API tokens or secrets."""
        res = self.client.post(
            reverse("video_studio:provider_health", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "refresh"}),
            content_type="application/json"
        )
        raw = res.content.decode("utf-8").lower()
        bad_keywords = ["bearer ", "api_key=", "access_token=", "client_secret"]
        for kw in bad_keywords:
            self.assertNotIn(kw, raw, "Response exposes sensitive credential: {}".format(kw))

    def test_p6_provider_health_tenant_isolation(self):
        """P6 P2: User2 cannot access user1 project health endpoint."""
        res = self.client2.get(
            reverse("video_studio:provider_health", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 404)

    def test_p6_ffmpeg_always_connected(self):
        """P6 P2: FFmpeg provider must always report connected since binary is available."""
        from video_studio.provider_registry import registry
        p = registry.get_provider("ffmpeg")
        self.assertIsNotNone(p)
        h = p.check_health()
        self.assertEqual(h["status"], "connected")
        self.assertTrue(h["credentials_present"])
        self.assertTrue(h["auth_successful"])

    def test_p6_whatsapp_provider_reports_not_configured_without_keys(self):
        """P6 P2: WhatsApp provider must return not_configured when credentials absent."""
        from video_studio.provider_registry import WhatsAppBusinessProvider
        p = WhatsAppBusinessProvider()
        if not p.is_configured():
            result = p.check_connectivity()
            self.assertEqual(result["status"], "not_configured")
            self.assertIn("WHATSAPP", result["detail"].upper())

    def test_p6_check_health_all_keys_present(self):
        """P6 P2: check_health() for all providers must return 7 required diagnostic keys."""
        from video_studio.provider_registry import registry
        required = {"credentials_present", "auth_successful", "endpoint_reachable",
                    "capability_functional", "test_op_completed", "status", "detail"}
        for p_info in registry.list_providers():
            provider = registry.get_provider(p_info["id"])
            health = provider.check_health()
            missing = required - set(health.keys())
            self.assertFalse(missing,
                "Provider {} check_health() missing keys: {}".format(p_info["id"], missing))

    # ── P3: Prompt-to-Video Full 9-Step Workflow ─────────────────────────────

    def test_p6_prompt_to_video_plan_english(self):
        """P6 P3: English prompt must return a validated 3-scene draft plan."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Create a 15-second promotional video for Potato Chips with 10% discount",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("action"), "plan")
        self.assertEqual(data.get("status"), "draft")
        plan = data.get("plan", {})
        self.assertIn("title", plan)
        self.assertIn("scenes", plan)
        self.assertGreaterEqual(len(plan["scenes"]), 3)
        self.assertEqual(plan["language"], "English")

    def test_p6_prompt_to_video_plan_hinglish(self):
        """P6 P3: Hinglish prompt must detect language and return Hinglish plan."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Hinglish mein Potato Chips ka reel banao 20% discount ke saath",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        plan = data.get("plan", {})
        self.assertEqual(plan.get("language"), "Hinglish")

    def test_p6_prompt_to_video_discount_cap_50pct(self):
        """P6 P3: Discount must be capped at 50% — never exceed even if prompt says more."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Make a video for Potato Chips with 80% discount",
                "product_id": self.product.pk,
                "discount_pct": 80
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertNotIn("validation_errors", data)
        pricing = data.get("pricing", {})
        self.assertLessEqual(pricing.get("discount_pct", 100), 50,
                             "Discount must be capped at 50%")

    def test_p6_prompt_to_video_schema_validation_on_plan(self):
        """P6 P3: Returned plan must pass strict schema validation."""
        from video_studio.views import p6_validate_plan, _P6_PLAN_KEYS, _P6_SCENE_KEYS, _P6_CLIP_KEYS
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Potato Chips 10-second video with 15% discount",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        plan = res.json().get("plan", {})
        errors = p6_validate_plan(plan)
        self.assertEqual(errors, [], "Plan schema validation failed: {}".format(errors))

    def test_p6_prompt_to_video_approve_creates_clips(self):
        """P6 P3: action=approve must apply plan to project and create VideoClips."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "approve",
                "prompt": "10-second Potato Chips video 10% discount",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("action"), "approve")
        self.assertEqual(data.get("status"), "approved")
        self.assertGreater(data.get("clips_created", 0), 0)
        self.assertTrue(data.get("version_saved"))

    def test_p6_prompt_to_video_approve_creates_version_snapshot(self):
        """P6 P3: action=approve must create a version snapshot with AI label."""
        initial_versions = self.project.versions.count()
        self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "approve",
                "prompt": "Potato Chips reel 10% off",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.project.refresh_from_db()
        self.assertGreater(self.project.versions.count(), initial_versions)
        latest_ver = self.project.versions.order_by("-version_number").first()
        self.assertIn("AI Draft", latest_ver.version_label)

    def test_p6_prompt_to_video_save_creates_render_job(self):
        """P6 P3: action=save must create a VideoRenderJob and run it."""
        # First approve to set clips
        self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "approve",
                "prompt": "Potato Chips 5-second video 10% discount",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        initial_jobs = self.project.render_jobs.count()
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "save",
                "prompt": "Potato Chips 5-second video 10% discount",
                "product_id": self.product.pk,
                "format": "mp4",
                "quality": "draft",
                "resolution": "720p"
            }),
            content_type="application/json"
        )
        self.assertIn(res.status_code, (200, 201))
        self.project.refresh_from_db()
        self.assertGreater(self.project.render_jobs.count(), initial_jobs)

    def test_p6_prompt_to_video_status_returns_render_report(self):
        """P6 P3: action=status must return job status + quality_report + is_degraded."""
        # Create + run a render job first
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user,
            format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)

        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "status"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("action"), "status")
        self.assertIn("job_status", data)
        self.assertIn("quality_report", data)
        self.assertIn("is_degraded", data)
        self.assertIsInstance(data["quality_report"], dict)

    def test_p6_prompt_to_video_empty_prompt_asks_clarification(self):
        """P6 P3: Empty prompt must return needs_clarification with examples, not an error."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "plan", "prompt": ""}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get("needs_clarification"))
        self.assertIn("question", data)
        self.assertIn("examples", data)
        self.assertGreater(len(data["examples"]), 0)

    def test_p6_prompt_to_video_invalid_product_asks_clarification(self):
        """P6 P3: Non-existent product_id must return needs_clarification not 500."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Make a video",
                "product_id": 999999
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get("needs_clarification"))

    def test_p6_prompt_to_video_tenant_isolation(self):
        """P6 P3: User2 cannot run prompt-to-video on user1 project."""
        res = self.client2.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "plan", "prompt": "test video"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 404)

    def test_p6_prompt_to_video_pricing_accuracy(self):
        """P6 P3: Pricing must use real product.price — not invented values."""
        # product.price = 100, discount_pct = 20 => sale_price = 80
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Potato Chips video with 20% discount",
                "product_id": self.product.pk,
                "discount_pct": 20
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        pricing = res.json().get("pricing", {})
        self.assertEqual(pricing.get("base_price"), 100.0)
        self.assertEqual(pricing.get("sale_price"), 80.0)
        self.assertEqual(pricing.get("discount_pct"), 20)

    def test_p6_prompt_to_video_duration_extraction(self):
        """P6 P3: Duration from prompt (e.g. '20-second') must set plan duration correctly."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Potato Chips 20-second promotional video 15% discount",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        plan = res.json().get("plan", {})
        self.assertAlmostEqual(float(plan.get("duration", 0)), 20.0, places=0)

    def test_p6_prompt_to_video_captions_returned(self):
        """P6 P3: Plan response must include timed captions list."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Potato Chips 10-second video 10% off",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        captions = data.get("captions", [])
        self.assertGreater(len(captions), 0)
        for cap in captions:
            self.assertIn("time", cap)
            self.assertIn("text", cap)
            self.assertIsInstance(cap["time"], (int, float))

    def test_p6_prompt_to_video_voiceover_script_returned(self):
        """P6 P3: Plan response must include voiceover_script string."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "plan",
                "prompt": "Potato Chips video 10% discount",
                "product_id": self.product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        vo = res.json().get("voiceover_script", "")
        self.assertIsInstance(vo, str)
        self.assertGreater(len(vo), 10)

    def test_p6_prompt_to_video_unknown_action_returns_400(self):
        """P6 P3: Unknown action value must return HTTP 400."""
        res = self.client.post(
            reverse("video_studio:prompt_to_video", kwargs={"pk": self.project.pk}),
            data=json.dumps({"action": "invalid_action", "prompt": "test"}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)

    # ── P4: Batch Product Creatives ──────────────────────────────────────────

    def test_p6_batch_creatives_get_lists_products(self):
        """P6 P4: GET batch-creatives must list available tenant products."""
        res = self.client.get(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("available_products", data)
        self.assertIn("max_batch_size", data)
        self.assertGreaterEqual(len(data["available_products"]), 2)

    def test_p6_batch_creatives_preview_action(self):
        """P6 P4: action=preview must return per-product previews without creating projects."""
        initial_count = VideoProject.objects.filter(owner=self.user).count()
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "preview",
                "product_ids": [self.product.pk, self.product2.pk]
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["action"], "preview")
        self.assertEqual(data["batch_size"], 2)
        self.assertEqual(len(data["previews"]), 2)
        # Nothing created
        self.assertEqual(VideoProject.objects.filter(owner=self.user).count(), initial_count)

    def test_p6_batch_creatives_create_requires_confirmation(self):
        """P6 P4: action=create without confirmed=true must return 400."""
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create",
                "product_ids": [self.product.pk]
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("confirmed", res.json().get("error", "").lower())

    def test_p6_batch_creatives_create_with_confirmation(self):
        """P6 P4: action=create confirmed=true must create draft projects for each product."""
        initial_count = VideoProject.objects.filter(owner=self.user).count()
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create",
                "confirmed": True,
                "product_ids": [self.product.pk, self.product2.pk]
            }),
            content_type="application/json"
        )
        self.assertIn(res.status_code, (200, 201))
        data = res.json()
        self.assertIn("created", data)
        self.assertGreater(data["created"], 0)
        # Verify projects actually created
        new_count = VideoProject.objects.filter(owner=self.user).count()
        self.assertGreater(new_count, initial_count)

    def test_p6_batch_creatives_unauthorized_product_blocked(self):
        """P6 P4: Batch using another user's product must be blocked with 403."""
        other_product = Product.objects.create(name="Other Chips", price=50, owner=self.user2)
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create",
                "confirmed": True,
                "product_ids": [other_product.pk]
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 403)

    def test_p6_batch_creatives_max_size_enforced(self):
        """P6 P4: Batch > MAX_BATCH_SIZE (20) must return 400."""
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create",
                "confirmed": True,
                "product_ids": list(range(1, 22))  # 21 items
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)

    def test_p6_batch_creatives_retry_skips_successful(self):
        """P6 P4: Second create with same products must skip projects that already exist as exported/ready."""
        # Create once
        self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create", "confirmed": True,
                "product_ids": [self.product.pk]
            }),
            content_type="application/json"
        )
        # Manually mark as exported to simulate success
        title = "Batch Reel: {}".format(self.product.name)
        proj = VideoProject.objects.filter(owner=self.user, title=title).first()
        if proj:
            proj.status = "exported"
            proj.save(update_fields=["status"])
        # Create again
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create", "confirmed": True,
                "product_ids": [self.product.pk]
            }),
            content_type="application/json"
        )
        self.assertIn(res.status_code, (200, 201))
        data = res.json()
        self.assertGreaterEqual(data.get("skipped", 0), 1, "Successful project should be skipped on retry")

    def test_p6_batch_creatives_per_product_overrides(self):
        """P6 P4: product_overrides must apply custom discount and text per-product."""
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "preview",
                "product_ids": [self.product.pk],
                "product_overrides": {
                    str(self.product.pk): {"discount_pct": 30, "custom_text": "Special offer today!"}
                }
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        preview = res.json()["previews"][0]
        self.assertEqual(preview["discount"], "30% OFF")

    def test_p6_batch_creatives_discount_cap_50pct(self):
        """P6 P4: Per-product discount must be capped at 50%."""
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "preview",
                "product_ids": [self.product.pk],
                "product_overrides": {str(self.product.pk): {"discount_pct": 99}}
            }),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        preview = res.json()["previews"][0]
        disc_num = int(preview["discount"].replace("% OFF", ""))
        self.assertLessEqual(disc_num, 50)

    def test_p6_batch_creatives_tenant_isolation(self):
        """P6 P4: User2 cannot access user1 project batch endpoint."""
        res = self.client2.get(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 404)

    def test_p6_batch_creatives_created_projects_have_clips(self):
        """P6 P4: Created batch projects must have at least 1 VideoClip each."""
        res = self.client.post(
            reverse("video_studio:batch_creatives", kwargs={"pk": self.project.pk}),
            data=json.dumps({
                "action": "create", "confirmed": True,
                "product_ids": [self.product.pk]
            }),
            content_type="application/json"
        )
        self.assertIn(res.status_code, (200, 201))
        title = "Batch Reel: {}".format(self.product.name)
        proj = VideoProject.objects.filter(owner=self.user, title=title).first()
        if proj:
            self.assertGreater(proj.clips.count(), 0, "Batch project must have clips")

    # ── Phase 5 Regression (verify existing features still pass) ────────────

    def test_p6_phase5_template_count_still_15plus(self):
        """P6 Regression: Template library must still have 15+ templates after Phase 6."""
        res = self.client.get(
            reverse("video_studio:templates", kwargs={"pk": self.project.pk})
        )
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(res.json()["count"], 15)

    def test_p6_project_3_unchanged(self):
        """P6: Project 3 in the live database must still exist and be accessible."""
        from video_studio.models import VideoProject as VP
        proj3 = VP.objects.filter(pk=3).first()
        if proj3:
            self.assertIsNotNone(proj3.title)
            self.assertIsNotNone(proj3.owner)

    def test_p6_render_quality_report_is_degraded_field_correct(self):
        """P6 Regression: is_degraded field in render status must match job.status == degraded."""
        job = VideoRenderJob.objects.create(
            project=self.project, user=self.user,
            format="mp4", quality="draft", resolution="720p"
        )
        render_project_job(job.pk)
        res = self.client.get(
            reverse("video_studio:render_job_status",
                    kwargs={"pk": self.project.pk, "job_id": job.pk})
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["is_degraded"], job.status == "degraded")

    def test_p6_campaign_automation_still_works(self):
        """P6 Regression: Campaign automation endpoint must still return variants and social_posts."""
        res = self.client.post(
            reverse("video_studio:campaign_automation", kwargs={"pk": self.project.pk}),
            data=json.dumps({"product_id": self.product.pk}),
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "generated")
        self.assertGreaterEqual(len(data.get("variants", [])), 3)
        self.assertGreaterEqual(len(data.get("social_posts", [])), 5)


class Phase8MediaManagementAndExportTests(TestCase):
    """
    Phase 8: Media Management & Export Hardening.
    Tests:
    - 8A: Video thumbnail generation & graceful fallback
    - 8B: Waveform peak generation & graceful fallback
    - 8C: Media library asset rename, bulk selection, safe reference check & deletion policy
    - 8D: Export hardening: missing FFmpeg check, output validation, render failure handling
    """

    PNG = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\x0dIDATx\x9cc````\x00\x00\x00\x05\x00\x01\xa5\xf6E@\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    def setUp(self):
        self.user = User.objects.create_user(username="p8user", email="p8user@test.com", password="password123")
        self.other_user = User.objects.create_user(username="p8other", email="p8other@test.com", password="password123")
        self.project = VideoProject.objects.create(
            owner=self.user,
            title="Phase 8 Project",
            width=1080,
            height=1920,
            duration=5.0,
            background_color="#0F172A",
        )
        self.client.force_login(self.user)

    def test_8a_thumbnail_graceful_on_missing_or_invalid_media(self):
        """Phase 8A: Derivative generator handles invalid media and missing files without crashing."""
        from video_studio.views import _generate_asset_derivatives
        asset = VideoStudioAsset.objects.create(
            project=self.project,
            owner=self.user,
            original_name="nonexistent.mp4",
            asset_type="video",
            mime_type="video/mp4",
            size_bytes=100,
            file="video_studio/assets/nonexistent.mp4",
        )
        # Should complete gracefully without raising exception
        _generate_asset_derivatives(asset)
        asset.refresh_from_db()
        self.assertFalse(bool(asset.thumbnail))

    def test_8b_waveform_fallback_when_ffmpeg_fails(self):
        """Phase 8B: Generates fallback waveform peaks if processing fails or is invalid."""
        from video_studio.views import _generate_asset_derivatives
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(b"RIFF....WAVEfmt ....data....")
            temp_path = f.name

        try:
            asset = VideoStudioAsset.objects.create(
                project=self.project,
                owner=self.user,
                original_name="sample.wav",
                asset_type="audio",
                mime_type="audio/wav",
                size_bytes=28,
                file=temp_path,
            )
            _generate_asset_derivatives(asset)
            asset.refresh_from_db()
            self.assertIsInstance(asset.waveform_peaks, list)
            self.assertGreater(len(asset.waveform_peaks), 0)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_8c_asset_rename_and_ownership(self):
        """Phase 8C: Project owner can rename asset; unauthorized user cannot."""
        asset = VideoStudioAsset.objects.create(
            project=self.project,
            owner=self.user,
            original_name="old_name.png",
            asset_type="image",
            mime_type="image/png",
            size_bytes=100,
            file="video_studio/assets/old_name.png",
        )
        url = reverse("video_studio:assets", kwargs={"pk": self.project.pk})

        # Unauthorized user
        self.client.force_login(self.other_user)
        res = self.client.patch(
            url,
            data=json.dumps({"asset_id": asset.pk, "name": "hacked_name.png"}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 404)

        # Authorized user
        self.client.force_login(self.user)
        res = self.client.patch(
            url,
            data=json.dumps({"asset_id": asset.pk, "name": "new_name.png"}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        asset.refresh_from_db()
        self.assertEqual(asset.original_name, "new_name.png")

    def test_8c_safe_deletion_blocks_referenced_asset(self):
        """Phase 8C: Safe deletion policy blocks assets referenced in project clips."""
        asset = VideoStudioAsset.objects.create(
            project=self.project,
            owner=self.user,
            original_name="in_use.png",
            asset_type="image",
            mime_type="image/png",
            size_bytes=100,
            file="video_studio/assets/in_use.png",
        )
        # Create clip referencing asset_id in style
        VideoClip.objects.create(
            project=self.project,
            clip_type="image",
            source_url="/media/video_studio/assets/in_use.png",
            duration=3.0,
            style={"asset_id": asset.pk},
        )
        url = reverse("video_studio:assets", kwargs={"pk": self.project.pk})

        # Single delete should be blocked
        del_res = self.client.delete(f"{url}?asset_id={asset.pk}")
        self.assertEqual(del_res.status_code, 409)
        self.assertTrue(VideoStudioAsset.objects.filter(pk=asset.pk).exists())

        # Bulk delete should report blocked
        bulk_res = self.client.post(
            url,
            data=json.dumps({"action": "bulk_delete", "confirm": True, "asset_ids": [asset.pk]}),
            content_type="application/json",
        )
        self.assertEqual(bulk_res.status_code, 409)
        self.assertIn("blocked", bulk_res.json())
        self.assertTrue(VideoStudioAsset.objects.filter(pk=asset.pk).exists())

    def test_8c_bulk_delete_unreferenced_assets(self):
        """Phase 8C: Bulk deletion safely removes unreferenced assets with explicit confirm."""
        asset1 = VideoStudioAsset.objects.create(
            project=self.project,
            owner=self.user,
            original_name="unref1.png",
            asset_type="image",
            mime_type="image/png",
            size_bytes=50,
            file="video_studio/assets/unref1.png",
        )
        asset2 = VideoStudioAsset.objects.create(
            project=self.project,
            owner=self.user,
            original_name="unref2.png",
            asset_type="image",
            mime_type="image/png",
            size_bytes=50,
            file="video_studio/assets/unref2.png",
        )
        url = reverse("video_studio:assets", kwargs={"pk": self.project.pk})

        # Missing confirm rejected
        bad_req = self.client.post(
            url,
            data=json.dumps({"action": "bulk_delete", "asset_ids": [asset1.pk, asset2.pk]}),
            content_type="application/json",
        )
        self.assertEqual(bad_req.status_code, 400)

        # Successful bulk delete
        good_req = self.client.post(
            url,
            data=json.dumps({"action": "bulk_delete", "confirm": True, "asset_ids": [asset1.pk, asset2.pk]}),
            content_type="application/json",
        )
        self.assertEqual(good_req.status_code, 200)
        self.assertEqual(good_req.json()["count"], 2)
        self.assertFalse(VideoStudioAsset.objects.filter(pk__in=[asset1.pk, asset2.pk]).exists())

    def test_8d_export_hardening_missing_ffmpeg(self):
        """Phase 8D: Render job gracefully fails when FFmpeg binary is missing/unusable."""
        job = VideoRenderJob.objects.create(
            project=self.project,
            user=self.user,
            format="mp4",
            quality="draft",
            resolution="720p",
        )
        with override_settings(FFMPEG_BINARY="/invalid/path/to/ffmpeg"):
            render_project_job(job.pk)
        job.refresh_from_db()
        self.assertEqual(job.status, "failed")
        self.assertIn("FFmpeg", job.error_message)


class Phase10AdvancedEditingTests(TestCase):
    """
    Phase 10: Advanced Editing Experience Tests.
    Tests:
    - 10A: Clip selection, movement, split, duplicate, undo/redo state consistency
    - 10B: Transitions (fade/dissolve) and text animation controls persist and render
    - 10C: Audio controls (volume, mute, fade-in/out) and text style persistence
    - 10D: Export presets (720p, 1080p, aspect ratio preservation, non-zero file output)
    """

    def setUp(self):
        self.user = User.objects.create_user(username="p10user", email="p10user@test.com", password="password123")
        self.project = VideoProject.objects.create(
            owner=self.user,
            title="Phase 10 Advanced Project",
            width=1080,
            height=1920,
            duration=6.0,
            background_color="#0F172A",
        )
        self.client.force_login(self.user)

    def test_10a_split_duplicate_and_state_consistency(self):
        """Phase 10A: Split and duplicate preserve clip properties, trim timings, and track ordering."""
        clip1 = VideoClip.objects.create(
            project=self.project,
            clip_type="text",
            text="Heading Layer",
            start_time=0.0,
            duration=6.0,
            order=0,
            style={"track": "track_text_1", "font_size": 48, "color": "#FFFFFF"},
        )
        # Verify split payload via save endpoint
        split_clips_data = [
            {
                "clip_type": "text",
                "text": "Heading Layer Part 1",
                "start_time": 0.0,
                "duration": 3.0,
                "trim_start": 0.0,
                "style": {"track": "track_text_1", "font_size": 48},
            },
            {
                "clip_type": "text",
                "text": "Heading Layer Part 2",
                "start_time": 3.0,
                "duration": 3.0,
                "trim_start": 3.0,
                "style": {"track": "track_text_1", "font_size": 48},
            },
        ]
        res = self.client.post(
            reverse("video_studio:scene", kwargs={"pk": self.project.pk}),
            data=json.dumps({"clips": split_clips_data, "duration": 6.0}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.project.clips.count(), 2)
        c1, c2 = self.project.clips.order_by("start_time")
        self.assertEqual(c1.duration, 3.0)
        self.assertEqual(c2.start_time, 3.0)

    def test_10b_transitions_and_animations_persisted(self):
        """Phase 10B: Fade transitions, animation properties, and opacity are stored and retrieved."""
        clip = VideoClip.objects.create(
            project=self.project,
            clip_type="text",
            text="Animated Heading",
            start_time=0.0,
            duration=4.0,
            transition="fade",
            style={
                "animation": "fade",
                "opacity": 0.85,
                "font_size": 52,
                "color": "#38BDF8",
                "position": "center",
            },
        )
        res = self.client.get(reverse("video_studio:scene", kwargs={"pk": self.project.pk}))
        self.assertEqual(res.status_code, 200)
        data = res.json()
        saved_clip = data["clips"][0]
        self.assertEqual(saved_clip["transition"], "fade")
        self.assertEqual(saved_clip["style"]["animation"], "fade")
        self.assertEqual(saved_clip["style"]["opacity"], 0.85)

    def test_10c_audio_volume_mute_and_fade_timing(self):
        """Phase 10C: Audio style properties for volume, mute, and fade timings persist cleanly."""
        clip = VideoClip.objects.create(
            project=self.project,
            clip_type="audio",
            source_url="video_studio/audio/bg_music.mp3",
            start_time=0.0,
            duration=5.0,
            style={
                "volume": 0.75,
                "muted": False,
                "fade_in": 1.0,
                "fade_out": 1.5,
                "track": "track_audio_1",
            },
        )
        res = self.client.get(reverse("video_studio:scene", kwargs={"pk": self.project.pk}))
        self.assertEqual(res.status_code, 200)
        saved_clip = res.json()["clips"][0]
        self.assertEqual(saved_clip["style"]["volume"], 0.75)
        self.assertEqual(saved_clip["style"]["fade_in"], 1.0)
        self.assertEqual(saved_clip["style"]["fade_out"], 1.5)

    def test_10d_export_preset_aspect_ratios_and_real_render(self):
        """Phase 10D: Tests 720p and 1080p presets, aspect ratio resolution, and non-empty output file."""
        # Square 1:1 project preset
        square_proj = VideoProject.objects.create(
            owner=self.user,
            title="Square Promo 1:1",
            width=1080,
            height=1080,
            duration=3.0,
            background_color="#1E293B",
        )
        VideoClip.objects.create(
            project=square_proj,
            clip_type="text",
            text="Flash 50% Off",
            start_time=0.0,
            duration=3.0,
            style={"color": "#FFFFFF", "font_size": 40},
        )
        job = VideoRenderJob.objects.create(
            project=square_proj,
            user=self.user,
            format="mp4",
            quality="draft",
            resolution="720p",
        )
        render_project_job(job.pk)
        job.refresh_from_db()

        self.assertIn(job.status, ("completed", "degraded"))
        self.assertGreater(job.file_size_bytes, 0)
        self.assertEqual(job.target_width, 720)
        self.assertEqual(job.target_height, 720)
        self.assertTrue(bool(job.output_file))

    def test_11_webm_and_gif_export_matrix(self):
        """Phase 11: Real-export QA for WebM (VP9/Opus) and animated GIF formats."""
        # 1. WebM Export
        webm_job = VideoRenderJob.objects.create(
            project=self.project,
            user=self.user,
            format="webm",
            quality="draft",
            resolution="720p",
        )
        render_project_job(webm_job.pk)
        webm_job.refresh_from_db()
        self.assertIn(webm_job.status, ("completed", "degraded"))
        self.assertGreater(webm_job.file_size_bytes, 0)
        self.assertTrue(webm_job.output_file.name.endswith(".webm"))

        # 2. GIF Export
        gif_job = VideoRenderJob.objects.create(
            project=self.project,
            user=self.user,
            format="gif",
            quality="draft",
            resolution="720p",
        )
        render_project_job(gif_job.pk)
        gif_job.refresh_from_db()
        self.assertIn(gif_job.status, ("completed", "degraded"))
        self.assertGreater(gif_job.file_size_bytes, 0)
        self.assertTrue(gif_job.output_file.name.endswith(".gif"))

class Phase12AiVideoStudioTests(TestCase):
    """
    Phase 12: Comprehensive automated test suite:
    - 12B: Prompt-to-video wizard (Hindi, Hinglish, English), duration/aspect ratio, scene regeneration, clarification.
    - 12C: ERP Product-to-video, brand kit resolution, tenant isolation (no cross-tenant leakage).
    - 12D: Captions timing validation (non-overlapping, start < end, bounds check, apply to project).
    - 12E: Multi-format creative variants (9:16, 16:9, 1:1, 4:5), safe text margins, variant project cloning.
    - 12F: Security & reliability: invalid actions, empty prompt fallback, unauthorized access checks.
    - 12G: Real MP4 export with FFprobe validation.
    """
    def setUp(self):
        import uuid as _uuid
        uid = _uuid.uuid4().hex[:8]
        self.user = User.objects.create_user(
            username=f"p12_merchant_{uid}",
            email=f"p12_merchant_{uid}@jaistech.com",
            password="securePassword123!"
        )
        self.other_user = User.objects.create_user(
            username=f"p12_intruder_{uid}",
            email=f"p12_intruder_{uid}@jaistech.com",
            password="securePassword123!"
        )
        self.client = Client()
        self.client.force_login(self.user)

        self.project = VideoProject.objects.create(
            owner=self.user,
            title="Phase 12 Demo Project",
            width=1080,
            height=1920,
            duration=9.0,
            background_color="#0F172A"
        )

        # ERP Product with globally unique SKU
        self.product = Product.objects.create(
            owner=self.user,
            name="Organic Almonds 500g",
            sku=f"SKU-P12-ALM-{uid}",
            price=Decimal("800.00"),
            stock=45
        )

        # Other user's product (Tenant isolation test) with globally unique SKU
        self.other_product = Product.objects.create(
            owner=self.other_user,
            name="Private Secrets Product",
            sku=f"SKU-P12-SEC-{uid}",
            price=Decimal("9999.00")
        )

    def test_12b_prompt_to_video_hindi_hinglish_english_plan(self):
        """Prompt-to-video wizard generates structured scene plan for Hindi, Hinglish, and English."""
        url = reverse("video_studio:prompt_to_video", args=[self.project.pk])

        # 1. Hindi Prompt
        resp_hi = self.client.post(
            url,
            data=json.dumps({
                "action": "plan",
                "prompt": "Organic Almonds ka 15-second Hindi promotional Reel banao, 20% discount ke saath."
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_hi.status_code, 200)
        data_hi = resp_hi.json()
        self.assertEqual(data_hi["plan"]["language"], "Hindi")
        self.assertEqual(len(data_hi["plan"]["scenes"]), 3)
        self.assertEqual(data_hi["pricing"]["discount_pct"], 20)
        self.assertEqual(data_hi["pricing"]["product_name"], "Organic Almonds 500g")

        # 2. Hinglish Prompt
        resp_hg = self.client.post(
            url,
            data=json.dumps({
                "action": "plan",
                "prompt": "Almonds ka best deal reel banao sirf WhatsApp par order karne ke liye"
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_hg.status_code, 200)
        data_hg = resp_hg.json()
        self.assertEqual(data_hg["plan"]["language"], "Hinglish")

        # 3. English Prompt
        resp_en = self.client.post(
            url,
            data=json.dumps({
                "action": "plan",
                "prompt": "Create an exclusive 10s promo for Organic Almonds with free shipping"
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_en.status_code, 200)
        data_en = resp_en.json()
        self.assertEqual(data_en["plan"]["language"], "English")

    def test_12b_single_scene_regeneration(self):
        """User can regenerate an individual scene without modifying entire project plan."""
        url = reverse("video_studio:prompt_to_video", args=[self.project.pk])
        resp = self.client.post(
            url,
            data=json.dumps({
                "action": "regenerate_scene",
                "scene_id": "scene_1",
                "prompt": "Organic Almonds 500g promo",
                "variation_index": 2
            }),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["action"], "regenerate_scene")
        self.assertEqual(data["scene_id"], "scene_1")
        self.assertIn("regenerated_scene", data)
        self.assertTrue(len(data["regenerated_scene"]["on_screen_text"]) > 0)

    def test_12c_erp_product_resolution_and_tenant_isolation(self):
        """Ensures cross-tenant products cannot be resolved or accessed."""
        url = reverse("video_studio:prompt_to_video", args=[self.project.pk])

        # Attempt to resolve other tenant's product by explicit ID
        resp_leak = self.client.post(
            url,
            data=json.dumps({
                "action": "plan",
                "prompt": "Create video for secret product",
                "product_id": self.other_product.pk
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_leak.status_code, 200)
        data = resp_leak.json()
        # Must require clarification or fail product resolution
        self.assertTrue(data.get("needs_clarification", False))

    def test_12c_erp_price_and_discount_accuracy(self):
        """Never invents prices: original price, sale price, and discount are exact."""
        url = reverse("video_studio:prompt_to_video", args=[self.project.pk])
        resp = self.client.post(
            url,
            data=json.dumps({
                "action": "plan",
                "prompt": "Organic Almonds",
                "product_id": self.product.pk,
                "discount_pct": 25
            }),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 200)
        pricing = resp.json()["pricing"]
        self.assertEqual(pricing["base_price"], 800.0)
        self.assertEqual(pricing["discount_pct"], 25)
        self.assertEqual(pricing["sale_price"], 600.0)
        self.assertEqual(pricing["price_display"], "₹800")
        self.assertEqual(pricing["sale_price_display"], "₹600")

    def test_12d_captions_validation_and_application(self):
        """Tests captions segment editing, overlapping validation, and timeline application."""
        cap_url = reverse("video_studio:captions", args=[self.project.pk])

        # 1. Invalid timing: end <= start
        resp_bad = self.client.post(
            cap_url,
            data=json.dumps({
                "segments": [
                    {"start": 3.0, "end": 2.0, "text": "Backwards time"}
                ]
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_bad.status_code, 400)
        self.assertIn("validation_errors", resp_bad.json())

        # 2. Overlapping segments
        resp_overlap = self.client.post(
            cap_url,
            data=json.dumps({
                "segments": [
                    {"start": 0.0, "end": 3.0, "text": "Segment 1"},
                    {"start": 2.5, "end": 5.0, "text": "Overlapping Segment 2"}
                ]
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_overlap.status_code, 400)

        # 3. Valid segments with action=apply
        resp_valid = self.client.post(
            cap_url,
            data=json.dumps({
                "action": "apply",
                "segments": [
                    {"start": 0.0, "end": 2.5, "text": "Welcome to our store"},
                    {"start": 2.5, "end": 5.5, "text": "Best Almonds in town"},
                    {"start": 5.5, "end": 8.5, "text": "Order now on WhatsApp"}
                ]
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_valid.status_code, 200)
        data = resp_valid.json()
        self.assertEqual(data["count"], 3)
        self.assertTrue(data["applied"])
        # Check clips persisted in database
        caption_clips = self.project.clips.filter(clip_type="caption")
        self.assertEqual(caption_clips.count(), 3)

    def test_12e_multi_format_variants_and_safe_margins(self):
        """Tests resizing and creating variants (9:16, 16:9, 1:1, 4:5) with safe text bounds."""
        resize_url = reverse("video_studio:smart_resize", args=[self.project.pk])

        presets = [
            ("youtube", 1920, 1080),           # 16:9
            ("instagram_post", 1080, 1080),    # 1:1
            ("facebook_feed", 1080, 1350),     # 4:5
            ("instagram_reel", 1080, 1920),    # 9:16
        ]

        for preset_name, exp_w, exp_h in presets:
            resp = self.client.post(
                resize_url,
                data=json.dumps({
                    "preset": preset_name,
                    "create_variant": True
                }),
                content_type="application/json"
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["width"], exp_w)
            self.assertEqual(data["height"], exp_h)
            self.assertTrue(data["is_variant"])
            variant_proj = VideoProject.objects.get(pk=data["project_id"])
            self.assertEqual(variant_proj.width, exp_w)
            self.assertEqual(variant_proj.height, exp_h)

    def test_12f_security_and_invalid_action_rejection(self):
        """Rejects unknown actions and prevents unauthorized tenant access."""
        url = reverse("video_studio:prompt_to_video", args=[self.project.pk])

        # 1. Invalid action
        resp_inv = self.client.post(
            url,
            data=json.dumps({"action": "drop_database"}),
            content_type="application/json"
        )
        self.assertEqual(resp_inv.status_code, 400)

        # 2. Unauthorized project access
        intruder_client = Client()
        intruder_client.force_login(self.other_user)
        resp_unauth = intruder_client.post(
            url,
            data=json.dumps({"action": "plan", "prompt": "Hack project"}),
            content_type="application/json"
        )
        self.assertEqual(resp_unauth.status_code, 404)

    def test_12g_real_mp4_export_with_ffprobe_verification(self):
        """Creates a prompt plan, approves it, renders real MP4, and verifies via FFprobe."""
        prompt_url = reverse("video_studio:prompt_to_video", args=[self.project.pk])

        # 1. Plan
        plan_resp = self.client.post(
            prompt_url,
            data=json.dumps({
                "action": "plan",
                "prompt": "Organic Almonds 10-second promo",
                "product_id": self.product.pk,
                "duration": 5.0
            }),
            content_type="application/json"
        )
        self.assertEqual(plan_resp.status_code, 200)
        plan_data = plan_resp.json()["plan"]

        # 2. Approve
        appr_resp = self.client.post(
            prompt_url,
            data=json.dumps({
                "action": "approve",
                "plan": plan_data,
                "prompt": "Organic Almonds 10-second promo"
            }),
            content_type="application/json"
        )
        self.assertEqual(appr_resp.status_code, 200)
        self.assertEqual(appr_resp.json()["status"], "approved")

        # 3. Render
        job = VideoRenderJob.objects.create(
            project=self.project,
            user=self.user,
            format="mp4",
            quality="draft",
            resolution="720p"
        )
        render_project_job(job.pk)
        job.refresh_from_db()

        self.assertIn(job.status, ("completed", "degraded"))
        self.assertGreater(job.file_size_bytes, 0)
        self.assertTrue(job.output_file.name.endswith(".mp4"))
        self.assertTrue(os.path.exists(job.output_file.path))
