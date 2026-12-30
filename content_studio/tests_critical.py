import io
import json

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import DesignElement, DesignProject, DesignTemplate, SocialPublishAttempt, StudioMediaAsset
from .services import save_design_version


def image_upload(name="image.png", color="blue"):
    output = io.BytesIO()
    Image.new("RGB", (16, 16), color).save(output, format="PNG")
    return SimpleUploadedFile(name, output.getvalue(), content_type="image/png")


class CriticalDesignTestCase(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email="studio@example.com", username="studio-user", mobile="9999999999", password="pass12345")
        self.other = User.objects.create_user(email="other@example.com", username="studio-other", mobile="8888888888", password="pass12345")
        self.client.force_login(self.user)

    def project(self, **kwargs):
        defaults = {"title": "Festival poster", "owner": self.user, "width": 1080, "height": 1350, "background_color": "#FFFFFF"}
        defaults.update(kwargs)
        return DesignProject.objects.create(**defaults)

    def test_dashboard_uses_shared_smart_ui(self):
        response = self.client.get(reverse("content_studio:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="sidebar"')
        self.assertContains(response, "JaisTech AI Marketing Studio")

    def test_project_creation_flow(self):
        response = self.client.post(reverse("content_studio:design_create"), {"title": "New festival poster", "width": 1080, "height": 1350, "background_color": "#FFFFFF"})
        self.assertEqual(response.status_code, 302)
        project = DesignProject.objects.get(title="New festival poster", owner=self.user)
        self.assertEqual((project.width, project.height), (1080, 1350))
        self.assertTrue(project.versions.filter(version_number="v1").exists())

    def test_public_template_creates_editable_owner_copy(self):
        template = DesignTemplate.objects.create(
            title="Sale square", owner=self.other, category="Instagram Post", is_public=True,
            thumbnail=image_upload("sale.png"), config={"width": 1080, "height": 1080, "background_color": "#112233", "elements": [{"type": "text", "content": "Big sale", "x": 32, "y": 40, "width": 900, "height": 100, "style": {"font_size": 44}}]},
        )
        response = self.client.post(reverse("content_studio:template_use", args=[template.pk]))
        self.assertEqual(response.status_code, 302)
        project = DesignProject.objects.get(owner=self.user, title=template.title)
        self.assertEqual((project.width, project.height, project.background_color), (1080, 1080, "#112233"))
        self.assertEqual(project.elements.get().content, "Big sale")
        self.assertEqual(project.versions.get(version_number="v1").snapshot["schema"], "jaistech.studio.scene.v1")

    def test_private_template_and_project_are_isolated(self):
        private_template = DesignTemplate.objects.create(title="Private", owner=self.other, category="Poster", thumbnail=image_upload("private.png"), config={})
        other_project = self.project(owner=self.other, title="Other design")
        self.assertEqual(self.client.get(reverse("content_studio:template_detail", args=[private_template.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("content_studio:template_use", args=[private_template.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("content_studio:design_editor", args=[other_project.pk])).status_code, 404)
        api = self.client.get("/api/v1/studio/templates/")
        self.assertEqual(api.status_code, 200)
        self.assertNotIn(private_template.pk, [item["id"] for item in api.json()["results"] if isinstance(api.json(), dict) and "results" in api.json()] if isinstance(api.json(), dict) and "results" in api.json() else [item["id"] for item in api.json()])

    def test_save_refresh_reopen_preserves_exact_scene(self):
        project = self.project()
        payload = {"title": "Saved Hindi डिजाइन", "width": 1200, "height": 630, "background_color": "#102030", "metadata": {"source": "test"}, "pages": [{"name": "Page 1", "width": 1200, "height": 630, "order": 0}], "elements": [{"element_type": "text", "x": 20, "y": 40, "width": 400, "height": 100, "rotation": 0, "opacity": 1, "content": "नमस्ते Sale", "style": {"font_size": 44, "color": "#FFFFFF"}, "z_index": 2}, {"element_type": "shape", "x": 10, "y": 10, "width": 200, "height": 60, "rotation": 0, "opacity": 1, "content": "", "style": {"fill": "#EF4444"}, "z_index": 1}]}
        response = self.client.post(f"/api/v1/studio/projects/{project.pk}/save-design/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        project.refresh_from_db()
        self.assertEqual((project.title, project.width, project.height, project.background_color), ("Saved Hindi डिजाइन", 1200, 630, "#102030"))
        self.assertEqual(project.elements.count(), 2)
        self.assertEqual(project.elements.get(element_type="text").content, "नमस्ते Sale")
        reopened = self.client.get(reverse("content_studio:design_editor", args=[project.pk]))
        self.assertEqual(reopened.status_code, 200)
        self.assertContains(reopened, "नमस्ते Sale")

    def test_versions_restore_complete_scene(self):
        project = self.project()
        DesignElement.objects.create(project=project, element_type="text", x=25, y=30, width=500, height=120, content="Original headline", style={"font_size": 40}, z_index=1)
        version = save_design_version(project=project, note="Original scene", created_by=self.user)
        project.width, project.height = 1200, 630
        project.save(update_fields=["width", "height"])
        project.elements.all().delete()
        response = self.client.post(reverse("content_studio:design_restore_version", args=[project.pk, version.pk]))
        self.assertEqual(response.status_code, 302)
        project.refresh_from_db()
        self.assertEqual((project.width, project.height, project.elements.get().content), (1080, 1350, "Original headline"))

    def test_actual_png_jpg_webp_and_qr_exports(self):
        project = self.project(width=320, height=240)
        DesignElement.objects.create(project=project, element_type="text", x=20, y=40, width=280, height=80, content="Working export", style={"font_size": 28, "color": "#0F172A", "text_align": "center"})
        DesignElement.objects.create(project=project, element_type="qr", x=20, y=130, width=80, height=80, content="https://example.com", style={})
        signatures = {"png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8", "webp": b"RIFF"}
        for extension, signature in signatures.items():
            url = reverse("content_studio:design_export_image", args=[project.pk, extension])
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.content.startswith(signature))
        qr = self.client.get(reverse("content_studio:qr_code"), {"data": "https://example.com", "size": 128})
        self.assertEqual(qr.status_code, 200)
        self.assertTrue(qr.content.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_media_upload_and_delete_are_owner_scoped(self):
        response = self.client.post(reverse("content_studio:media_upload"), {"file": image_upload("upload.png", "red")})
        self.assertEqual(response.status_code, 201)
        asset = StudioMediaAsset.objects.get(owner=self.user)
        self.assertEqual(response.json()["asset"]["id"], asset.pk)
        other_asset = StudioMediaAsset.objects.create(owner=self.other, name="other", file=image_upload("other.png"), media_type="image", content_type="image/png", file_size=10)
        self.assertEqual(self.client.post(reverse("content_studio:media_delete", args=[other_asset.pk])).status_code, 404)

    def test_legacy_content_studio_editor_routes_redirect_safely(self):
        project = self.project()
        response = self.client.get("/content-studio/editor/")
        self.assertEqual(response.status_code, 302)
        response = self.client.get(f"/content-studio/editor/{project.pk}/")
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"/studio/designs/{project.pk}/editor/", response["Location"])

    def test_social_publish_records_blocked_attempt_without_provider(self):
        project = self.project()
        response = self.client.post(reverse("content_studio:social_publish", args=[project.pk]), {"platform": "instagram", "caption": "Launch"})
        self.assertEqual(response.status_code, 302)
        attempt = SocialPublishAttempt.objects.get(project=project, owner=self.user)
        self.assertEqual(attempt.status, "blocked")
        self.assertEqual(attempt.platform, "instagram")

    def test_ai_suggestions_are_generated_from_owned_scene(self):
        project = self.project()
        DesignElement.objects.create(project=project, element_type="text", content="Diwali Sale")
        response = self.client.get(reverse("content_studio:ai_suggestions", args=[project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Diwali Sale", response.json()["suggestions"][0]["text"])

    def test_ai_suggestions_with_festive_and_hindi_parameters(self):
        project = self.project()
        DesignElement.objects.create(project=project, element_type="text", content="Dhamaka")
        response = self.client.get(
            reverse("content_studio:ai_suggestions", args=[project.pk]),
            {"goal": "festive", "language": "hi", "tone": "festive"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(any("त्योहार" in item["text"] for item in data["suggestions"]))

    def test_social_publish_scheduling_and_get_attempts_api(self):
        project = self.project()
        # Post scheduled attempt via AJAX
        response = self.client.post(
            reverse("content_studio:social_publish", args=[project.pk]),
            {"platform": "facebook", "caption": "Festival Announcement", "schedule_time": "2026-10-20T18:00"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["attempt"]["status"], "scheduled")

        # Query GET attempts API
        get_resp = self.client.get(reverse("content_studio:social_publish", args=[project.pk]))
        self.assertEqual(get_resp.status_code, 200)
        self.assertTrue(len(get_resp.json()["attempts"]) >= 1)
        self.assertEqual(get_resp.json()["attempts"][0]["platform"], "facebook")

    def test_visual_template_gallery_renders_image_first_cards_and_filters(self):
        """Test gallery renders Header, Categories, Search, and Image cards."""
        from .seed_data import seed_starter_templates
        seed_starter_templates(self.user)

        # 1. Main Gallery Page
        res = self.client.get(reverse("content_studio:template_list"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Discover Templates")
        self.assertContains(res, "Choose a design, customize it, and create your own.")
        self.assertContains(res, "Blank Design")
        self.assertContains(res, "starter_restaurant-food-offer")

        # 2. Search filtering
        res_search = self.client.get(reverse("content_studio:template_list"), {"q": "Burger"})
        self.assertEqual(res_search.status_code, 200)
        self.assertContains(res_search, "Gourmet Burger Special")
        self.assertNotContains(res_search, "Luxury Villa")

        # 3. Category filtering
        res_cat = self.client.get(reverse("content_studio:template_list"), {"cat": "restaurant-food"})
        self.assertEqual(res_cat.status_code, 200)
        self.assertContains(res_cat, "Gourmet Burger Special")

        # 4. Size filtering
        res_size = self.client.get(reverse("content_studio:template_list"), {"size": "1280x720"})
        self.assertEqual(res_size.status_code, 200)
        self.assertContains(res_size, "High CTR YouTube Video Thumbnail")
        self.assertNotContains(res_size, "Gourmet Burger Special")

        # 5. Video templates tab
        res_videos = self.client.get(reverse("content_studio:template_list"), {"type": "videos"})
        self.assertEqual(res_videos.status_code, 200)
        self.assertContains(res_videos, "Videos and Reels")

    def test_blank_design_themes_screen_and_presets(self):
        """Test Screen B: Start from a blank design / Themes page with dimensions and actions."""
        from .seed_data import seed_starter_templates
        seed_starter_templates(self.user)

        res = self.client.get(reverse("content_studio:themes"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Start from a blank design")
        self.assertContains(res, "Get started with a design size or upload your own media")
        self.assertContains(res, "Search for a size or design template")
        self.assertContains(res, "Popular")
        self.assertContains(res, "Social Media")
        self.assertContains(res, "Marketing")
        self.assertContains(res, "Menus")
        self.assertContains(res, "Documents")
        self.assertContains(res, "Digital")
        self.assertContains(res, "Videos")
        self.assertContains(res, "Online Ads")
        self.assertContains(res, "Upload")
        self.assertContains(res, "Create with AI")
        self.assertContains(res, "Custom Dimensions")
        self.assertContains(res, "Instagram Post")
        self.assertContains(res, "1080 × 1080 px")

        # Category filtering on Themes
        res_cat = self.client.get(reverse("content_studio:themes"), {"cat": "videos"})
        self.assertEqual(res_cat.status_code, 200)
        self.assertContains(res_cat, "YouTube Thumbnail")

        # Search filtering on Themes
        res_search = self.client.get(reverse("content_studio:themes"), {"q": "Flyer"})
        self.assertEqual(res_search.status_code, 200)
        self.assertContains(res_search, "Portrait Flyer")

        # Create blank canvas via size preset form
        create_res = self.client.post(reverse("content_studio:design_create"), {
            "title": "Instagram Post Design",
            "width": 1080,
            "height": 1080,
            "background_color": "#FFFFFF",
        })
        self.assertEqual(create_res.status_code, 302)
        project = DesignProject.objects.filter(owner=self.user, title="Instagram Post Design").latest("created_at")
        self.assertEqual(project.width, 1080)
        self.assertEqual(project.height, 1080)