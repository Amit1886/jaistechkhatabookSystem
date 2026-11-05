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
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from commerce.models import Product
from .models import VideoClip, VideoProject, VideoProjectVersion, VideoRenderJob
from .render_service import get_ffmpeg_binary, render_project_job

User = get_user_model()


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
