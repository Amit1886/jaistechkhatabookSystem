# Generated for whatsapp Hub Phase 0+1
# Adds: is_active_provider, last_health_check_at, health_check_detail to WhatsAppAccount
#       Extended Status choices (NOT_CONFIGURED, ACTIVE, PAUSED, DISABLED_BY_ADMIN)
#       UniqueConstraint: at most one is_active_provider=True per owner
#       New ProviderSwitchLog model (hub audit trail)
#
# Safe to apply on existing databases:
#   - All new fields have defaults (False, None, "")
#   - Constraint is partial (only affects rows where is_active_provider=True)
#   - Existing rows have is_active_provider=False by default → no constraint violations
#   - No existing data is modified

import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("whatsapp", "0007_whatsapp_operator"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # -----------------------------------------------------------------
        # 1. Add hub fields to WhatsAppAccount
        # -----------------------------------------------------------------
        migrations.AddField(
            model_name="whatsappaccount",
            name="is_active_provider",
            field=models.BooleanField(default=False, db_index=True),
        ),
        migrations.AddField(
            model_name="whatsappaccount",
            name="last_health_check_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="whatsappaccount",
            name="health_check_detail",
            field=models.CharField(blank=True, default="", max_length=500),
        ),

        # -----------------------------------------------------------------
        # 2. Extend WhatsAppAccount.status field to accept new choice values
        #    (Django stores text choices as varchar — no schema change needed,
        #     but we alter the field so Django's migration state is consistent)
        # -----------------------------------------------------------------
        migrations.AlterField(
            model_name="whatsappaccount",
            name="status",
            field=models.CharField(
                choices=[
                    ("not_configured",   "Not Configured"),
                    ("disconnected",     "Disconnected"),
                    ("connecting",       "Connecting"),
                    ("connected",        "Connected"),
                    ("active",           "Active (Sending)"),
                    ("paused",           "Paused"),
                    ("error",            "Error"),
                    ("disabled",         "Disabled"),
                    ("disabled_by_admin","Disabled by Admin"),
                ],
                db_index=True,
                default="disconnected",
                max_length=24,
            ),
        ),

        # -----------------------------------------------------------------
        # 3. Partial unique constraint: at most one active provider per owner
        # -----------------------------------------------------------------
        migrations.AddConstraint(
            model_name="whatsappaccount",
            constraint=models.UniqueConstraint(
                fields=["owner"],
                condition=models.Q(is_active_provider=True),
                name="uniq_wa_one_active_provider_per_owner",
            ),
        ),

        # -----------------------------------------------------------------
        # 4. Create ProviderSwitchLog model
        # -----------------------------------------------------------------
        migrations.CreateModel(
            name="ProviderSwitchLog",
            fields=[
                ("id",              models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("event_type",      models.CharField(choices=[("activate","Activated"),("deactivate","Deactivated"),("pause","Paused"),("switch","Switched"),("error","Error")], db_index=True, max_length=16)),
                ("status",          models.CharField(choices=[("success","Success"),("failed","Failed"),("rollback","Rolled Back")], default="success", max_length=16)),
                ("idempotency_key", models.CharField(max_length=255, unique=True)),
                ("detail",          models.JSONField(blank=True, default=dict)),
                ("created_at",      models.DateTimeField(auto_now_add=True, db_index=True)),
                ("owner",           models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="provider_switch_logs", to=settings.AUTH_USER_MODEL)),
                ("from_account",    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="switch_logs_from", to="whatsapp.whatsappaccount")),
                ("to_account",      models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="switch_logs_to",   to="whatsapp.whatsappaccount")),
                ("initiated_by",    models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="initiated_provider_switches", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "db_table":  "whatsapp_provider_switch_logs",
                "ordering":  ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="providerswitchlog",
            index=models.Index(fields=["owner", "-created_at"], name="wa_psl_owner_dt_idx"),
        ),
        migrations.AddIndex(
            model_name="providerswitchlog",
            index=models.Index(fields=["from_account", "-created_at"], name="wa_psl_from_acc_dt_idx"),
        ),
        migrations.AddIndex(
            model_name="providerswitchlog",
            index=models.Index(fields=["to_account", "-created_at"], name="wa_psl_to_acc_dt_idx"),
        ),
    ]
