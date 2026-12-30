from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import SMSProviderSettings, SMSTemplate


class SMSUserFacingManagementTests(TestCase):
    def setUp(self):
        # Production access middleware correctly redirects inactive users to OTP
        # verification. These tests exercise an authenticated, active tenant user.
        self.user = get_user_model().objects.create_user(username="sms-tenant", email="sms-tenant@example.test", password="safe-test-password", is_active=True)
        self.admin = get_user_model().objects.create_superuser(username="sms-global-admin", email="sms-global-admin@example.test", password="safe-test-password")
        self.provider = SMSProviderSettings.objects.create(provider=SMSProviderSettings.Provider.FAST2SMS, api_key="test-secret", sender_id="BILLEN", is_active=True)
        self.enabled = SMSTemplate.objects.create(title="Enabled shared", template_type=SMSTemplate.TemplateType.ORDER, message_text="Hello {{name}}", enabled=True)
        self.disabled = SMSTemplate.objects.create(title="Disabled private draft", template_type=SMSTemplate.TemplateType.ORDER, message_text="Draft", enabled=False)

    def test_dashboard_uses_user_facing_management_routes(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("sms_center:dashboard"))
        self.assertContains(response, reverse("sms_center:provider_list"))
        self.assertContains(response, reverse("sms_center:template_list"))
        self.assertNotContains(response, "/superadmin/sms_center/smsprovidersettings/")
        self.assertNotContains(response, "/superadmin/sms_center/smstemplate/")

    def test_tenant_user_sees_safe_provider_status_not_secret_or_edit(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("sms_center:provider_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fast2SMS")
        self.assertNotContains(response, "test-secret")
        denied = self.client.post(reverse("sms_center:provider_list"), {"provider": "google", "api_key": "other", "sender_id": "X", "is_active": "on"})
        self.assertRedirects(denied, reverse("sms_center:provider_list"))
        self.assertFalse(SMSProviderSettings.objects.filter(provider="google").exists())

    def test_tenant_user_only_sees_enabled_global_templates(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("sms_center:template_list"))
        self.assertContains(response, self.enabled.title)
        self.assertNotContains(response, self.disabled.title)

    def test_global_admin_can_create_template_without_admin_redirect(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("sms_center:template_list"), {"title": "Admin template", "template_type": "alert", "message_text": "Hi {{name}}", "enabled": "on", "dlt_template_id": ""})
        self.assertRedirects(response, reverse("sms_center:template_list"))
        self.assertTrue(SMSTemplate.objects.filter(title="Admin template").exists())
