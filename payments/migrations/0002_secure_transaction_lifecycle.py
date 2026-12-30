from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("commerce", "0001_initial"),
        ("payments", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="paymenttransaction",
            name="invoice",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="payment_transactions", to="commerce.invoice"),
        ),
        migrations.AddField(model_name="paymenttransaction", name="provider", field=models.CharField(blank=True, db_index=True, max_length=30)),
        migrations.AddField(model_name="paymenttransaction", name="currency", field=models.CharField(default="INR", max_length=3)),
        migrations.AddField(model_name="paymenttransaction", name="gateway_order_id", field=models.CharField(blank=True, db_index=True, max_length=128)),
        migrations.AddField(model_name="paymenttransaction", name="provider_payment_id", field=models.CharField(blank=True, db_index=True, max_length=128)),
        migrations.AddField(model_name="paymenttransaction", name="provider_event_id", field=models.CharField(blank=True, db_index=True, max_length=128)),
        migrations.AddField(model_name="paymenttransaction", name="idempotency_key", field=models.CharField(blank=True, max_length=96, null=True, unique=True)),
        migrations.AddField(model_name="paymenttransaction", name="settled_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AlterField(
            model_name="paymenttransaction",
            name="status",
            field=models.CharField(choices=[("initiated", "Initiated"), ("pending", "Pending"), ("success", "Success"), ("failed", "Failed"), ("cancelled", "Cancelled"), ("refunded", "Refunded")], default="initiated", max_length=20),
        ),
    ]
