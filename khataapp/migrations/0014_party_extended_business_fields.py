from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("khataapp", "0013_transaction_audit_refs"),
    ]

    operations = [
        migrations.AddField(
            model_name="party",
            name="alias",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.AddField(
            model_name="party",
            name="aliases",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="party",
            name="print_name",
            field=models.CharField(blank=True, default="", max_length=150),
        ),
        migrations.AddField(
            model_name="party",
            name="party_group",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.AddField(
            model_name="party",
            name="address_2",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="party",
            name="address_3",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="party",
            name="address_4",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="party",
            name="country",
            field=models.CharField(blank=True, default="India", max_length=80),
        ),
        migrations.AddField(
            model_name="party",
            name="state",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.AddField(
            model_name="party",
            name="telephone",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.AddField(
            model_name="party",
            name="fax",
            field=models.CharField(blank=True, default="", max_length=30),
        ),
        migrations.AddField(
            model_name="party",
            name="contact_person",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="party",
            name="transport",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="party",
            name="station",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="party",
            name="distance_km",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="party",
            name="previous_year_balance",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name="party",
            name="balance_type",
            field=models.CharField(choices=[("DR", "Dr"), ("CR", "Cr")], default="DR", max_length=2),
        ),
        migrations.AddField(
            model_name="party",
            name="dealer_type",
            field=models.CharField(blank=True, default="", max_length=60),
        ),
        migrations.AddField(
            model_name="party",
            name="tin",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="party",
            name="ward",
            field=models.CharField(blank=True, default="", max_length=60),
        ),
        migrations.AddField(
            model_name="party",
            name="cst_no",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="party",
            name="lst_no",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="party",
            name="lbt_no",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="party",
            name="ie_code",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="party",
            name="aadhaar_number",
            field=models.CharField(blank=True, default="", max_length=12),
        ),
        migrations.AddField(
            model_name="party",
            name="pan",
            field=models.CharField(blank=True, default="", max_length=10),
        ),
        migrations.AddField(
            model_name="party",
            name="bank_name",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="party",
            name="ifsc_code",
            field=models.CharField(blank=True, default="", max_length=11),
        ),
        migrations.AddField(
            model_name="party",
            name="swift_code",
            field=models.CharField(blank=True, default="", max_length=11),
        ),
        migrations.AddField(
            model_name="party",
            name="enable_email_query",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="party",
            name="enable_sms_query",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="party",
            name="notes",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="party",
            name="optional_fields",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
