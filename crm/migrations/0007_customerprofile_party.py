import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0006_ensure_deal_company_column"),
        ("khataapp", "0014_party_extended_business_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="customerprofile",
            name="party",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="crm_profile",
                to="khataapp.party",
            ),
        ),
    ]
