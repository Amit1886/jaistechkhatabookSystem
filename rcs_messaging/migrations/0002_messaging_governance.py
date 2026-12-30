# Generated manually for the additive messaging governance foundation.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("platform_identity", "0001_initial"),
        ("rcs_messaging", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="MessagingTemplateVersion",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("source_system", models.CharField(max_length=32)), ("source_reference", models.CharField(max_length=180)), ("version_number", models.PositiveIntegerField(default=1)),
                ("channel", models.CharField(max_length=12, choices=[("sms", "SMS"), ("rcs", "RCS"), ("whatsapp", "WhatsApp")])), ("language", models.CharField(max_length=16, default="en")),
                ("content_snapshot", models.JSONField(default=dict)), ("variable_schema", models.JSONField(default=list, blank=True)), ("media_references", models.JSONField(default=list, blank=True)), ("brand_reference", models.CharField(max_length=180, blank=True, default="")), ("change_summary", models.CharField(max_length=500, blank=True, default="")),
                ("status", models.CharField(max_length=24, db_index=True, default="draft", choices=[("draft", "Draft"), ("submitted", "Submitted for review"), ("under_review", "Under review"), ("approved", "Approved internally"), ("changes_requested", "Changes requested"), ("rejected", "Rejected"), ("archived", "Archived")])),
                ("provider_status", models.CharField(max_length=20, default="not_submitted", choices=[("not_submitted", "Not submitted"), ("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("unknown", "Unknown"), ("not_applicable", "Not applicable")])), ("provider_reference", models.CharField(max_length=180, blank=True, default="")),
                ("approved_at", models.DateTimeField(null=True, blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)), ("updated_at", models.DateTimeField(auto_now=True)),
                ("approved_by", models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL, related_name="messaging_template_versions_approved", to=settings.AUTH_USER_MODEL)), ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="messaging_template_versions_created", to=settings.AUTH_USER_MODEL)), ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="messaging_template_versions", to="platform_identity.tenant")),
            ],
        ),
        migrations.CreateModel(
            name="MessagingTemplateReview",
            fields=[("id", models.BigAutoField(primary_key=True, auto_created=True, serialize=False, verbose_name="ID")), ("action", models.CharField(max_length=24, choices=[("submitted", "Submitted"), ("under_review", "Under review"), ("approved", "Approved"), ("changes_requested", "Changes requested"), ("rejected", "Rejected"), ("archived", "Archived")])), ("comment", models.TextField(blank=True, default="")), ("created_at", models.DateTimeField(auto_now_add=True)), ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="messaging_template_reviews", to=settings.AUTH_USER_MODEL)), ("version", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reviews", to="rcs_messaging.messagingtemplateversion"))],
            options={"ordering": ("created_at", "id")},
        ),
        migrations.CreateModel(
            name="MessagingCampaignDraft",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)), ("name", models.CharField(max_length=180)), ("channel", models.CharField(max_length=12, choices=[("sms", "SMS"), ("rcs", "RCS"), ("whatsapp", "WhatsApp")])), ("content_snapshot", models.JSONField(default=dict)), ("asset_references", models.JSONField(default=list, blank=True)), ("intended_provider", models.CharField(max_length=64, blank=True, default="")), ("intended_sender", models.CharField(max_length=120, blank=True, default="")), ("schedule_config", models.JSONField(default=dict, blank=True)), ("status", models.CharField(max_length=24, db_index=True, default="draft", choices=[("draft", "Draft"), ("validation_failed", "Validation failed"), ("pending_approval", "Pending approval"), ("approved", "Approved"), ("scheduled", "Scheduled"), ("cancelled", "Cancelled")])), ("idempotency_key", models.CharField(max_length=96, db_index=True)), ("created_at", models.DateTimeField(auto_now_add=True)), ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="messaging_campaign_drafts_created", to=settings.AUTH_USER_MODEL)), ("template_version", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="campaign_drafts", to="rcs_messaging.messagingtemplateversion")), ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="messaging_campaign_drafts", to="platform_identity.tenant")),
            ],
        ),
        migrations.AddConstraint(model_name="messagingtemplateversion", constraint=models.UniqueConstraint(fields=("tenant", "source_system", "source_reference", "channel", "version_number"), name="msg_tpl_version_once")),
        migrations.AddIndex(model_name="messagingtemplateversion", index=models.Index(fields=["tenant", "channel", "status", "updated_at"], name="msg_tpl_tenant_state_idx")),
        migrations.AddConstraint(model_name="messagingcampaigndraft", constraint=models.UniqueConstraint(fields=("tenant", "idempotency_key"), name="msg_campaign_idempotency_once")),
        migrations.AddIndex(model_name="messagingcampaigndraft", index=models.Index(fields=["tenant", "channel", "status", "created_at"], name="msg_campaign_tenant_state_idx")),
    ]
