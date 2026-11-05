from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("content_studio", "0011_phase2_dynamic_barcode")]
    operations = [
        migrations.CreateModel(
            name="SocialPublishAttempt",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("platform", models.CharField(max_length=40)),
                ("caption", models.TextField(blank=True, default="")),
                ("status", models.CharField(choices=[("pending", "Pending"), ("blocked", "Blocked"), ("published", "Published"), ("failed", "Failed")], default="pending", max_length=20)),
                ("error_message", models.TextField(blank=True, default="")),
                ("provider_post_id", models.CharField(blank=True, default="", max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="social_publish_attempts", to=settings.AUTH_USER_MODEL)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="social_publish_attempts", to="content_studio.designproject")),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]