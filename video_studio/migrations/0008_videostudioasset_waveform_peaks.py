from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("video_studio", "0007_videostudiotemplate_owner_and_more")]
    operations = [
        migrations.AddField(
            model_name="videostudioasset",
            name="waveform_peaks",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
