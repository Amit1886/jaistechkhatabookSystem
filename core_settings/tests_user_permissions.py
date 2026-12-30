"""
Regression tests for user permissions view and template rendering.
URL: /settings/permissions/
"""

import pytest
from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User, UserProfile
from billing.models import Plan, PlanPermissions


class UserPermissionsViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='test_perm_user',
            email='test_perm@example.com',
            password='TestPassword123!'
        )
        self.plan = Plan.objects.create(
            name='Standard Plan',
            price=499.00,
            active=True
        )
        self.plan_perm = PlanPermissions.objects.create(
            plan=self.plan,
            allow_dashboard=True,
            allow_reports=True,
            allow_pdf_export=True,
            allow_excel_export=False,
            allow_analytics=True,
            allow_add_party=True,
            allow_edit_party=True,
            allow_delete_party=False,
            max_parties=50,
            allow_add_transaction=True,
            allow_edit_transaction=True,
            allow_delete_transaction=False,
            allow_bulk_transaction=False,
            allow_commerce=True,
            allow_warehouse=False,
            allow_orders=True,
            allow_inventory=True,
            allow_whatsapp=True,
            allow_sms=False,
            allow_email=True,
            allow_ledger=True,
            allow_credit_report=True,
            allow_settings=False,
            allow_users=False,
            allow_api_access=False
        )
        self.profile = UserProfile.objects.create(
            user=self.user,
            plan=self.plan
        )

    def test_unauthenticated_redirect(self):
        response = self.client.get('/settings/permissions/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_authenticated_user_permissions_render_success(self):
        self.client.force_login(self.user)
        response = self.client.get('/settings/permissions/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core_settings/user_permissions.html')
        
        content = response.content.decode('utf-8')
        # Check plan name rendered
        self.assertIn('Standard Plan', content)
        # Check category headers rendered
        self.assertIn('Dashboard &amp; Reports', content)
        self.assertIn('Party Management', content)
        self.assertIn('Transactions', content)
        self.assertIn('Commerce &amp; Warehouse', content)
        self.assertIn('Communication', content)
        self.assertIn('Ledger &amp; Credit', content)
        self.assertIn('Admin &amp; Settings', content)
        # Check specific permission values
        self.assertIn('50 parties', content)
        self.assertIn('Allowed', content)
        self.assertIn('Disabled', content)

    def test_hindi_language_compatibility(self):
        self.client.force_login(self.user)
        response = self.client.get('/settings/permissions/', HTTP_ACCEPT_LANGUAGE='hi')
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('Standard Plan', content)
