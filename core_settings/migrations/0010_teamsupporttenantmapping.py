# Generated manually for the explicit Team & Support identity bridge.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core_settings", "0009_landingclient_landingmarketingfeature_and_more"),
        ("platform_identity", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="TeamSupportTenantMapping",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("approved_at", models.DateTimeField(auto_now_add=True)),
                ("note", models.CharField(blank=True, default="", max_length=500)),
                ("approved_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="approved_team_support_mappings", to=settings.AUTH_USER_MODEL)),
                ("branch", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="crm_company_mappings", to="platform_identity.branch")),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_team_support_mappings", to=settings.AUTH_USER_MODEL)),
                ("crm_company", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="team_support_tenant_mapping", to="core_settings.companysettings")),
                ("platform_company", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="crm_company_mapping", to="platform_identity.company")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="crm_company_mappings", to="platform_identity.tenant")),
            ],
            options={
                "verbose_name": "Team & Support tenant mapping",
                "verbose_name_plural": "Team & Support tenant mappings",
            },
        ),
    ]
