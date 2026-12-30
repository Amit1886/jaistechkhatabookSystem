from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from content_studio.models import DesignProject

User = get_user_model()


class DraftRecoveryEditorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="draft_user_a", email="draft_a@example.com", password="pw")
        self.other_user = User.objects.create_user(username="draft_user_b", email="draft_b@example.com", password="pw")
        self.project = DesignProject.objects.create(
            owner=self.user,
            title="Draft Test Project",
            width=800,
            height=600,
        )

    def test_editor_renders_draft_recovery_config_and_banner(self):
        self.client.force_login(self.user)
        url = reverse("content_studio:design_editor", kwargs={"pk": self.project.pk})
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("studio_drafts.js", html)
        self.assertIn(f"userId: {self.user.id}", html)
        self.assertIn("serverUpdatedAt:", html)
        self.assertIn('id="draftRecoveryBanner"', html)
        self.assertIn('id="restoreDraftBtn"', html)
        self.assertIn('id="discardDraftBtn"', html)
