from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile as AccountUserProfile
from apps.platform.identity.models import Branch, Company, Tenant, TenantMembership
from apps.platform.workforce.models import EmployeeProfile
from core_settings.models import CompanySettings, TeamSupportTenantMapping
from core_settings.team_support_mapping import approve_team_support_mapping


class TeamSupportMappingTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.superadmin = User.objects.create_superuser("root-map", "root-map@example.test", "safe-password")
        self.member = User.objects.create_user("member-map", "member-map@example.test", "safe-password")
        self.crm_company = CompanySettings.objects.create(company_name="CRM A")
        self.tenant = Tenant.objects.create(name="Tenant A", slug="tenant-a", owner=self.superadmin)
        self.company = Company.objects.create(tenant=self.tenant, name="Platform A")
        self.branch = Branch.objects.create(tenant=self.tenant, company=self.company, name="Main", code="MAIN-A")

    def test_mapping_is_explicit_idempotent_and_unique(self):
        mapping, created = approve_team_support_mapping(
            crm_company_id=self.crm_company.pk,
            tenant_id=self.tenant.pk,
            platform_company_id=self.company.pk,
            branch_id=self.branch.pk,
            actor=self.superadmin,
            note="verified",
        )
        self.assertTrue(created)
        self.assertEqual(mapping.approved_by, self.superadmin)
        same, created = approve_team_support_mapping(
            crm_company_id=self.crm_company.pk,
            tenant_id=self.tenant.pk,
            platform_company_id=self.company.pk,
            branch_id=self.branch.pk,
            actor=self.superadmin,
        )
        self.assertFalse(created)
        self.assertEqual(same.pk, mapping.pk)
        self.assertEqual(TeamSupportTenantMapping.objects.count(), 1)

    def test_cross_tenant_company_is_rejected(self):
        other_tenant = Tenant.objects.create(name="Tenant B", slug="tenant-b", owner=self.superadmin)
        other_company = Company.objects.create(tenant=other_tenant, name="Platform B")
        with self.assertRaises(ValidationError):
            approve_team_support_mapping(
                crm_company_id=self.crm_company.pk,
                tenant_id=self.tenant.pk,
                platform_company_id=other_company.pk,
                branch_id=None,
                actor=self.superadmin,
            )

    def test_non_superuser_cannot_approve_mapping(self):
        with self.assertRaises(ValidationError):
            approve_team_support_mapping(
                crm_company_id=self.crm_company.pk,
                tenant_id=self.tenant.pk,
                platform_company_id=self.company.pk,
                branch_id=self.branch.pk,
                actor=self.member,
            )
        self.assertFalse(TeamSupportTenantMapping.objects.exists())

    def test_inactive_tenant_and_company_are_rejected_without_mapping(self):
        self.tenant.status = Tenant.Status.SUSPENDED
        self.tenant.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            approve_team_support_mapping(
                crm_company_id=self.crm_company.pk,
                tenant_id=self.tenant.pk,
                platform_company_id=self.company.pk,
                branch_id=None,
                actor=self.superadmin,
            )
        self.tenant.status = Tenant.Status.ACTIVE
        self.tenant.save(update_fields=["status"])
        self.company.is_active = False
        self.company.save(update_fields=["is_active"])
        with self.assertRaises(ValidationError):
            approve_team_support_mapping(
                crm_company_id=self.crm_company.pk,
                tenant_id=self.tenant.pk,
                platform_company_id=self.company.pk,
                branch_id=None,
                actor=self.superadmin,
            )
        self.assertFalse(TeamSupportTenantMapping.objects.exists())

    def test_cross_tenant_and_wrong_company_branch_are_rejected(self):
        other_company = Company.objects.create(tenant=self.tenant, name="Platform A2")
        wrong_company_branch = Branch.objects.create(
            tenant=self.tenant, company=other_company, name="Other", code="OTHER-A"
        )
        foreign_tenant = Tenant.objects.create(name="Tenant Branch", slug="tenant-branch", owner=self.superadmin)
        foreign_company = Company.objects.create(tenant=foreign_tenant, name="Platform Branch")
        foreign_branch = Branch.objects.create(
            tenant=foreign_tenant, company=foreign_company, name="Foreign", code="FOREIGN-A"
        )
        for branch in (wrong_company_branch, foreign_branch):
            with self.assertRaises(ValidationError):
                approve_team_support_mapping(
                    crm_company_id=self.crm_company.pk,
                    tenant_id=self.tenant.pk,
                    platform_company_id=self.company.pk,
                    branch_id=branch.pk,
                    actor=self.superadmin,
                )
        self.assertFalse(TeamSupportTenantMapping.objects.exists())

    def test_conflicting_mapping_is_rejected_without_mutating_existing_record(self):
        mapping, _ = approve_team_support_mapping(
            crm_company_id=self.crm_company.pk,
            tenant_id=self.tenant.pk,
            platform_company_id=self.company.pk,
            branch_id=self.branch.pk,
            actor=self.superadmin,
            note="initial approval",
        )
        alternative = Company.objects.create(tenant=self.tenant, name="Platform Alternative")
        with self.assertRaises(ValidationError):
            approve_team_support_mapping(
                crm_company_id=self.crm_company.pk,
                tenant_id=self.tenant.pk,
                platform_company_id=alternative.pk,
                branch_id=None,
                actor=self.superadmin,
            )
        mapping.refresh_from_db()
        self.assertEqual(mapping.platform_company_id, self.company.pk)
        self.assertEqual(mapping.note, "initial approval")
        self.assertEqual(TeamSupportTenantMapping.objects.count(), 1)

    def test_mapping_page_is_superadmin_only_and_has_scoped_selection_controls(self):
        url = reverse("core_settings:team_support_mapping")
        anonymous = self.client.get(url)
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn("/accounts/login/", anonymous["Location"])

        self.client.force_login(self.member)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.superadmin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Team &amp; Support Identity Mapping")
        self.assertContains(response, "id=\"platform_company\"")
        self.assertContains(response, "Select a tenant first")

    def test_workspace_is_gated_until_mapping_and_membership_exist(self):
        AccountUserProfile.objects.create(
            user=self.member, company=self.crm_company, full_name="Member", mobile="9999999999"
        )
        self.client.force_login(self.member)
        response = self.client.get(reverse("accounts:team_support_workspace"))
        self.assertContains(response, "Team workspace is gated")
        self.assertContains(response, "must explicitly approve")

    def test_workspace_never_lists_another_tenant_employee(self):
        approve_team_support_mapping(
            crm_company_id=self.crm_company.pk,
            tenant_id=self.tenant.pk,
            platform_company_id=self.company.pk,
            branch_id=self.branch.pk,
            actor=self.superadmin,
        )
        AccountUserProfile.objects.create(
            user=self.member, company=self.crm_company, full_name="Member", mobile="9999999999"
        )
        TenantMembership.objects.create(tenant=self.tenant, company=self.company, branch=self.branch, user=self.member)
        EmployeeProfile.objects.create(tenant=self.tenant, user=self.member, employee_code="EMP-A", company=self.company)

        User = get_user_model()
        outsider = User.objects.create_user("outsider-map", "outsider-map@example.test", "safe-password")
        other_tenant = Tenant.objects.create(name="Tenant C", slug="tenant-c", owner=self.superadmin)
        other_company = Company.objects.create(tenant=other_tenant, name="Platform C")
        EmployeeProfile.objects.create(tenant=other_tenant, user=outsider, employee_code="EMP-C", company=other_company)

        self.client.force_login(self.member)
        response = self.client.get(reverse("accounts:team_support_workspace"))
        self.assertContains(response, "EMP-A")
        self.assertNotContains(response, "EMP-C")
