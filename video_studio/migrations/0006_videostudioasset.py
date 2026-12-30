# Generated manually for the project-owned Video Studio media library.

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("video_studio", "0005_phase5_degraded_status_quality_report"),
    ]

    operations = [
        migrations.CreateModel(
            name="VideoStudioAsset",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file", models.FileField(upload_to="video_studio/assets/%Y/%m/")),
                ("thumbnail", models.ImageField(blank=True, null=True, upload_to="video_studio/thumbnails/%Y/%m/")),
                ("original_name", models.CharField(max_length=255)),
                ("asset_type", models.CharField(choices=[("image", "Image"), ("video", "Video"), ("audio", "Audio")], max_length=10)),
                ("mime_type", models.CharField(max_length=100)),
                ("size_bytes", models.BigIntegerField(default=0)),
                ("width", models.PositiveIntegerField(blank=True, null=True)),
                ("height", models.PositiveIntegerField(blank=True, null=True)),
                ("duration", models.FloatField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="video_studio_assets", to=settings.AUTH_USER_MODEL)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assets", to="video_studio.videoproject")),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
