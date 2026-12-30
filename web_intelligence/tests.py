from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient


class WebIntelligenceAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(username="researcher", password="test-password")
        self.client.force_authenticate(self.user)

    @override_settings(PARALLEL_API_KEY="test-key")
    @patch("web_intelligence.services.parallel.requests.post")
    def test_search_normalizes_sources(self, post):
        post.return_value.json.return_value = {
            "results": [{"title": "ABC", "url": "https://abc.example", "excerpts": ["Public fact"]}]
        }
        post.return_value.raise_for_status.return_value = None
        response = self.client.post(
            "/api/v1/web-intelligence/search/", {"objective": "Research ABC"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sources"][0]["source_type"], "Web Research")
        self.assertNotIn("test-key", response.content.decode())

    def test_extract_rejects_private_ip(self):
        response = self.client.post(
            "/api/v1/web-intelligence/extract/", {"url": "http://127.0.0.1/admin"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_search_is_denied(self):
        unauthenticated_client = APIClient()
        response = unauthenticated_client.post(
            "/api/v1/web-intelligence/search/", {"objective": "Research ABC"}, format="json"
        )
        self.assertEqual(response.status_code, 403)