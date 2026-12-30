from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class VideoProject(models.Model):
    STATUS_CHOICES = (("draft", "Draft"), ("ready", "Ready"), ("exported", "Exported"))

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="video_projects")
    title = models.CharField(max_length=200)
    width = models.PositiveIntegerField(default=1080)
    height = models.PositiveIntegerField(default=1920)
    duration = models.FloatField(default=0)
    background_color = models.CharField(max_length=7, default="#0F172A")
    metadata = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)


class VideoClip(models.Model):
    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="clips")
    clip_type = models.CharField(max_length=20, choices=(("video", "Video"), ("image", "Image"), ("text", "Text"), ("audio", "Audio")))
    source_url = models.TextField(blank=True, default="")
    text = models.TextField(blank=True, default="")
    start_time = models.FloatField(default=0)
    duration = models.FloatField(default=3)
    trim_start = models.FloatField(default=0)
    style = models.JSONField(default=dict, blank=True)
    order = models.PositiveIntegerField(default=0)
    transition = models.CharField(max_length=30, blank=True, default="cut")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("order", "id")


class Audio(models.Model):
    TYPE_CHOICES = (("music", "Music"), ("sound_effect", "Sound Effect"), ("voiceover", "Voiceover"))

    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="audios")
    name = models.CharField(max_length=200)
    file = models.FileField(upload_to="video_studio/audio/%Y/%m/")
    duration = models.FloatField(default=0)
    audio_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="music")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.name


class VideoStudioAsset(models.Model):
    """A project-owned uploaded file used by the editor and its timeline.

    Clips deliberately keep their existing ``source_url`` contract for render
    compatibility; ``asset_id`` is stored in the clip style by the editor.  The
    asset record supplies ownership, safe storage URLs, and library metadata.
    """

    TYPE_CHOICES = (("image", "Image"), ("video", "Video"), ("audio", "Audio"))

    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="assets")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="video_studio_assets")
    file = models.FileField(upload_to="video_studio/assets/%Y/%m/")
    thumbnail = models.ImageField(upload_to="video_studio/thumbnails/%Y/%m/", blank=True, null=True)
    original_name = models.CharField(max_length=255)
    asset_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.BigIntegerField(default=0)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    duration = models.FloatField(null=True, blank=True)
    waveform_peaks = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.original_name


class ProjectContact(models.Model):
    CONTACT_TYPE_CHOICES = (
        ("customer", "Customer"),
        ("lead", "Lead"),
        ("vendor", "Vendor"),
        ("supplier", "Supplier"),
        ("staff", "Staff"),
    )

    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="contacts")
    contact_type = models.CharField(max_length=20, choices=CONTACT_TYPE_CHOICES)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")
    display_name = models.CharField(max_length=200, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        unique_together = ("project", "contact_type", "content_type", "object_id")

    def __str__(self):
        return f"{self.get_contact_type_display()}: {self.display_name}"


class ProjectCampaign(models.Model):
    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="campaigns")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")
    campaign_name = models.CharField(max_length=200, blank=True, default="")
    platform = models.CharField(max_length=20, blank=True, default="")
    status = models.CharField(max_length=20, blank=True, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.campaign_name or f"Campaign {self.object_id}"


class VideoRenderJob(models.Model):
    STATUS_CHOICES = (
        ("queued", "Queued"),
        ("preparing", "Preparing"),
        ("rendering", "Rendering"),
        ("encoding", "Encoding"),
        ("uploading", "Uploading"),
        ("completed", "Completed"),
        ("degraded", "Degraded (Fallback)"),
        ("failed", "Failed"),
    )
    FORMAT_CHOICES = (("mp4", "MP4 (H.264 / AAC)"), ("webm", "WebM (VP9 / Opus)"), ("gif", "GIF Animation"))
    QUALITY_CHOICES = (("draft", "Draft"), ("standard", "Standard"), ("high", "High"), ("pro", "Professional"))
    RESOLUTION_CHOICES = (("720p", "720p HD"), ("1080p", "1080p Full HD"), ("1440p", "1440p 2K"), ("4k", "4K Ultra HD"))

    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="render_jobs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="video_render_jobs")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued")
    progress = models.PositiveIntegerField(default=0)
    current_step = models.CharField(max_length=100, blank=True, default="Queued in rendering worker...")
    error_message = models.TextField(blank=True, default="")
    format = models.CharField(max_length=10, choices=FORMAT_CHOICES, default="mp4")
    quality = models.CharField(max_length=20, choices=QUALITY_CHOICES, default="standard")
    resolution = models.CharField(max_length=10, choices=RESOLUTION_CHOICES, default="1080p")
    target_width = models.PositiveIntegerField(default=1080)
    target_height = models.PositiveIntegerField(default=1920)
    output_file = models.FileField(upload_to="video_studio/renders/%Y/%m/", blank=True, null=True)
    thumbnail_file = models.FileField(upload_to="video_studio/thumbnails/%Y/%m/", blank=True, null=True)
    file_size_bytes = models.BigIntegerField(default=0)
    render_duration_seconds = models.FloatField(default=0.0)
    settings_snapshot = models.JSONField(default=dict, blank=True)
    render_quality_report = models.JSONField(default=dict, blank=True)  # Phase 5: quality metrics
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"RenderJob {self.pk} - {self.project.title} ({self.status} {self.progress}%)"


class VideoProjectVersion(models.Model):
    project = models.ForeignKey(VideoProject, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField(default=1)
    version_label = models.CharField(max_length=100, default="Version 1")
    snapshot_data = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-version_number", "-created_at")

    def __str__(self):
        return f"{self.project.title} - {self.version_label} (v{self.version_number})"


class VideoStudioTemplate(models.Model):
    """
    Ready-made Video Studio template library model backed by Django database.
    Supports categorized templates, placeholders, aspect ratios, previews,
    and structured scenes/clips for beginner-friendly creation.
    """
    CATEGORY_CHOICES = (
        ("retail_wholesale", "Retail & Wholesale Product Ads"),
        ("festival_seasonal", "Festival Offers & Seasonal Promotions"),
        ("discount_clearance", "Discount & Clearance Sales"),
        ("reels_shorts", "Instagram Reels & YouTube Shorts"),
        ("whatsapp_status", "WhatsApp Status"),
        ("business_intro", "Business Introductions"),
        ("product_demo", "Product Demonstrations"),
        ("testimonials", "Customer Testimonials"),
        ("new_arrivals", "New Arrivals & Launches"),
        ("food_restaurant", "Restaurant & Food Promotions"),
        ("real_estate", "Real Estate Promotions"),
        ("educational", "Educational & Explainer"),
        ("corporate", "Corporate Presentations"),
        ("before_after", "Before & After Promotions"),
    )
    VISIBILITY_CHOICES = (("private", "Only me"), ("public", "Public"))

    template_id = models.CharField(max_length=100, unique=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="video_studio_templates")
    source_project = models.ForeignKey(VideoProject, on_delete=models.SET_NULL, null=True, blank=True, related_name="saved_templates")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default="reels_shorts")
    aspect_ratio = models.CharField(max_length=20, default="9:16")  # 9:16, 16:9, 1:1, 4:5
    width = models.PositiveIntegerField(default=1080)
    height = models.PositiveIntegerField(default=1920)
    duration = models.FloatField(default=6.0)
    preview_color = models.CharField(max_length=20, default="#6366F1")
    background_color = models.CharField(max_length=20, default="#0F172A")
    thumbnail_url = models.TextField(blank=True, default="")
    scenes_data = models.JSONField(default=list, blank=True)
    clips_data = models.JSONField(default=list, blank=True)
    placeholder_definitions = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default="private")
    version = models.PositiveIntegerField(default=1)
    popularity_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-popularity_count", "-updated_at")

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"

