from django.db import transaction
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils.text import slugify

from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from core_settings.models import CompanySettings, TeamSupportTenantMapping

User = get_user_model()

# Explicit preconditions: abort if the database changed since inspection.
owner = User.objects.filter(
    pk=5,
    username="crm360demo",
    email="crm360demo@example.com",
    is_active=True,
    is_superuser=False,
).first()

superadmin = User.objects.filter(
    pk=2,
    username="admin",
    is_active=True,
    is_superuser=True,
).first()

crm = CompanySettings.objects.filter(
    pk=1,
    company_name="CRM 360 Demo Company",
).first()

if not owner:
    raise SystemExit("STOP: Approved existing owner user ID 5 did not match.")
if not superadmin:
    raise SystemExit("STOP: Superadmin ID 2 did not match; no changes made.")
if not crm:
    raise SystemExit("STOP: CRM Company ID 1 did not match; no changes made.")

if any(m.objects.exists() for m in (Tenant, Company, Branch, TenantMembership)):
    raise SystemExit("STOP: Identity records are no longer empty; inspect before proceeding.")
if TeamSupportTenantMapping.objects.exists():
    raise SystemExit("STOP: Mapping already exists; inspect before proceeding.")

slug = slugify("CRM 360 Demo Company")
if Tenant.objects.filter(slug=slug).exists():
    raise SystemExit("STOP: Tenant slug already exists.")

with transaction.atomic():
    tenant = Tenant(
        name="CRM 360 Demo Company",
        slug=slug,
        status="active",
        owner=owner,
        metadata={},
    )
    tenant.full_clean()
    tenant.save()

    company = Company(
        tenant=tenant,
        name="CRM 360 Demo Company",
        legal_name="",
        gst_number="",
        is_active=True,
        metadata={},
    )
    company.full_clean()
    company.save()

    branch = Branch(
        tenant=tenant,
        company=company,
        name="Main Branch",
        code="CRM360-MAIN",
        address="",
        is_active=True,
        metadata={},
    )
    branch.full_clean()
    branch.save()

    membership = TenantMembership(
        tenant=tenant,
        company=company,
        branch=branch,
        user=owner,
        is_active=True,
        is_owner=True,
        metadata={},
    )
    membership.full_clean()
    membership.save()

    print("IDENTITY SETUP CREATED")
    print("Tenant ID:", tenant.pk)
    print("Company ID:", company.pk)
    print("Branch ID:", branch.pk)
    print("Membership ID:", membership.pk)
    print("Tenant owner ID:", owner.pk)
    print("Superadmin unchanged:", superadmin.pk, superadmin.username)
