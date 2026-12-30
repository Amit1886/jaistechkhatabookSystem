from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class BrandKit(models.Model):
    name = models.CharField(max_length=200)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="brand_kits",
    )
    primary_color = models.CharField(max_length=7, default="#000000")
    secondary_color = models.CharField(max_length=7, default="#FFFFFF")
    accent_color = models.CharField(max_length=7, default="#2563EB")
    font_family = models.CharField(max_length=100, default="Arial")
    business_name = models.CharField(max_length=200, blank=True, default="")
    phone = models.CharField(max_length=32, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    website = models.URLField(blank=True, default="")
    address = models.TextField(blank=True, default="")
    social_links = models.JSONField(default=dict, blank=True)
    logo = models.ImageField(upload_to="brand_kits/", blank=True, null=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class DesignProject(models.Model):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("in_progress", "In Progress"),
        ("review", "Review"),
        ("published", "Published"),
        ("archived", "Archived"),
    ]

    title = models.CharField(max_length=200)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="design_projects",
    )
    brand_kit = models.ForeignKey(
        BrandKit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="projects",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    width = models.PositiveIntegerField(default=1080)
    height = models.PositiveIntegerField(default=1080)
    background_color = models.CharField(max_length=7, default="#FFFFFF")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title


class SocialPublishAttempt(models.Model):
    STATUS_CHOICES = (("pending", "Pending"), ("blocked", "Blocked"), ("published", "Published"), ("failed", "Failed"))

    project = models.ForeignKey(DesignProject, on_delete=models.CASCADE, related_name="social_publish_attempts")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_publish_attempts")
    platform = models.CharField(max_length=40)
    caption = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    error_message = models.TextField(blank=True, default="")
    provider_post_id = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)


class DesignElement(models.Model):
    ELEMENT_TYPES = [
        ("text", "Text"),
        ("image", "Image"),
        ("video", "Video"),
        ("shape", "Shape"),
        ("line", "Line"),
        ("frame", "Frame"),
        ("qr", "QR Code"),
        ("barcode", "Barcode"),
        ("sticker", "Sticker"),
        ("icon", "Icon"),
        ("svg", "SVG"),
    ]

    project = models.ForeignKey(
        DesignProject,
        on_delete=models.CASCADE,
        related_name="elements",
    )
    element_type = models.CharField(max_length=20, choices=ELEMENT_TYPES)
    x = models.FloatField(default=0)
    y = models.FloatField(default=0)
    width = models.FloatField(default=100)
    height = models.FloatField(default=100)
    rotation = models.FloatField(default=0)
    opacity = models.FloatField(default=1.0)
    content = models.TextField(blank=True)
    style = models.JSONField(default=dict, blank=True)
    z_index = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["z_index", "created_at"]

    def __str__(self):
        return f"{self.element_type} - {self.project.title}"


class DesignPage(models.Model):
    project = models.ForeignKey(
        DesignProject,
        on_delete=models.CASCADE,
        related_name="pages",
    )
    name = models.CharField(max_length=100)
    width = models.PositiveIntegerField(default=1080)
    height = models.PositiveIntegerField(default=1080)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.project.title} - {self.name}"


class DesignComment(models.Model):
    project = models.ForeignKey(
        DesignProject,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    content = models.TextField()
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Comment by {self.author} on {self.project}"


class DesignFont(models.Model):
    name = models.CharField(max_length=100, unique=True)
    family = models.CharField(max_length=100)
    file = models.FileField(upload_to="fonts/")
    is_premium = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class DesignIcon(models.Model):
    name = models.CharField(max_length=100)
    svg_content = models.TextField()
    tags = models.JSONField(default=list, blank=True)
    is_premium = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class DesignSticker(models.Model):
    name = models.CharField(max_length=100)
    image = models.ImageField(upload_to="stickers/")
    tags = models.JSONField(default=list, blank=True)
    is_premium = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class DesignTemplate(models.Model):
    """An editable scene, either global or private to one Studio owner."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    title = models.CharField(max_length=200)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="design_templates",
        blank=True,
        null=True,
    )
    category = models.CharField(max_length=100)
    subcategory = models.CharField(max_length=100, blank=True, default="")
    tags = models.JSONField(default=list, blank=True)
    industry = models.CharField(max_length=100, blank=True, default="")
    language = models.CharField(max_length=16, default="en")
    orientation = models.CharField(max_length=16, blank=True, default="")
    width = models.PositiveIntegerField(default=1080)
    height = models.PositiveIntegerField(default=1080)
    thumbnail = models.ImageField(upload_to="templates/")
    preview_image = models.ImageField(upload_to="templates/", blank=True, null=True)
    config = models.JSONField(default=dict)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    is_public = models.BooleanField(default=False)
    is_premium = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_recommended = models.BooleanField(default=False)
    usage_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_featured", "-usage_count", "-created_at"]

    def __str__(self):
        return self.title


class DesignTemplateFavorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorite_design_templates",
    )
    template = models.ForeignKey(
        DesignTemplate,
        on_delete=models.CASCADE,
        related_name="favorites",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "template"], name="unique_design_template_favorite"),
        ]


class StudioMediaAsset(models.Model):
    """Tenant-owned reusable Studio media backed by Django's configured storage."""

    class MediaType(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"
        AUDIO = "audio", "Audio"
        LOGO = "logo", "Logo"
        SVG = "svg", "SVG"
        STICKER = "sticker", "Sticker"
        ICON = "icon", "Icon"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="studio_media_assets")
    name = models.CharField(max_length=200)
    file = models.FileField(upload_to="studio_media/%Y/%m/")
    thumbnail = models.ImageField(upload_to="studio_media_thumbnails/%Y/%m/", blank=True, null=True)
    media_type = models.CharField(max_length=12, choices=MediaType.choices, db_index=True)
    category = models.CharField(max_length=80, blank=True, default="", db_index=True)
    tags = models.JSONField(default=list, blank=True)
    is_favorite = models.BooleanField(default=False, db_index=True)
    content_type = models.CharField(max_length=100, blank=True, default="")
    file_size = models.PositiveBigIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "media_type", "created_at"], name="studio_media_owner_type_idx"),
            models.Index(fields=["owner", "is_favorite", "created_at"], name="studio_media_owner_fav_idx"),
        ]

    def __str__(self):
        return self.name

class DesignVersion(models.Model):
    project = models.ForeignKey(
        DesignProject,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.CharField(max_length=20)
    snapshot = models.JSONField(default=dict)
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("project", "version_number")

    def __str__(self):
        return f"{self.project.title} v{self.version_number}"


class DesignShareLink(models.Model):
    project = models.ForeignKey(
        DesignProject,
        on_delete=models.CASCADE,
        related_name="share_links",
    )
    token = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    can_edit = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Share link for {self.project.title}"


class UsageRecord(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="usage_records",
    )
    project = models.ForeignKey(
        DesignProject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    action = models.CharField(max_length=100)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} - {self.action}"


# ===========================================================================
# Phase 7 — Social Media Content Studio
# ===========================================================================

class ContentPost(models.Model):
    """A piece of social content that can be published to one or more platforms."""

    class Platform(models.TextChoices):
        FACEBOOK  = "facebook",  "Facebook"
        INSTAGRAM = "instagram", "Instagram"
        LINKEDIN  = "linkedin",  "LinkedIn"
        YOUTUBE   = "youtube",   "YouTube"
        TWITTER   = "twitter",   "Twitter/X"
        WHATSAPP  = "whatsapp",  "WhatsApp Status"
        OTHER     = "other",     "Other"

    class ContentType(models.TextChoices):
        POST      = "post",      "Post"
        REEL      = "reel",      "Reel / Short Video"
        STORY     = "story",     "Story"
        VIDEO     = "video",     "Long-form Video"
        PROMO     = "promo",     "Promotional Creative"
        CAROUSEL  = "carousel",  "Carousel"

    class PostStatus(models.TextChoices):
        DRAFT      = "draft",      "Draft"
        PENDING    = "pending",    "Pending Approval"
        APPROVED   = "approved",   "Approved"
        SCHEDULED  = "scheduled",  "Scheduled"
        PUBLISHED  = "published",  "Published"
        FAILED     = "failed",     "Failed"
        REJECTED   = "rejected",   "Rejected"

    owner            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="content_posts")
    company          = models.ForeignKey("core_settings.CompanySettings", on_delete=models.CASCADE, null=True, blank=True, related_name="content_posts")
    campaign         = models.ForeignKey("marketing.Campaign", on_delete=models.SET_NULL, null=True, blank=True, related_name="content_posts")
    brand_kit        = models.ForeignKey(BrandKit, on_delete=models.SET_NULL, null=True, blank=True)
    design_project   = models.ForeignKey(DesignProject, on_delete=models.SET_NULL, null=True, blank=True, related_name="content_posts")

    title            = models.CharField(max_length=200)
    platform         = models.CharField(max_length=20, choices=Platform.choices, db_index=True)
    content_type     = models.CharField(max_length=20, choices=ContentType.choices, default=ContentType.POST)
    status           = models.CharField(max_length=20, choices=PostStatus.choices, default=PostStatus.DRAFT, db_index=True)

    # Content
    caption          = models.TextField(blank=True, default="")
    hashtags         = models.TextField(blank=True, default="", help_text="Space-separated hashtags")
    primary_image    = models.ImageField(upload_to="content_posts/%Y/%m/", null=True, blank=True)
    media_urls       = models.JSONField(default=list, blank=True, help_text="List of media file URLs for carousel/multi-image")
    video_script     = models.TextField(blank=True, default="")

    # Scheduling
    scheduled_at     = models.DateTimeField(null=True, blank=True, db_index=True)
    published_at     = models.DateTimeField(null=True, blank=True)
    provider_post_id = models.CharField(max_length=200, blank=True, default="")

    # Approval
    approval_required = models.BooleanField(default=False)
    approved_by      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_content_posts")
    approved_at      = models.DateTimeField(null=True, blank=True)

    # Platform targeting
    platform_config  = models.JSONField(default=dict, blank=True, help_text="Platform-specific settings (format, aspect ratio, etc.)")

    # AI generation
    ai_generated     = models.BooleanField(default=False)
    ai_prompt        = models.TextField(blank=True, default="")

    # Analytics
    likes            = models.PositiveIntegerField(default=0)
    comments         = models.PositiveIntegerField(default=0)
    shares           = models.PositiveIntegerField(default=0)
    reach            = models.PositiveIntegerField(default=0)
    impressions      = models.PositiveIntegerField(default=0)

    error_message    = models.TextField(blank=True, default="")
    metadata         = models.JSONField(default=dict, blank=True)
    created_at       = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at       = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["company", "platform", "status"]),
            models.Index(fields=["company", "scheduled_at"]),
        ]
        verbose_name        = "Content Post"
        verbose_name_plural = "Content Posts"

    def __str__(self):
        return f"[{self.get_platform_display()}] {self.title}"


class ContentApproval(models.Model):
    """Approval workflow record for a ContentPost."""

    class Action(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REVISION = "revision", "Needs Revision"

    content_post = models.ForeignKey(ContentPost, on_delete=models.CASCADE, related_name="approvals")
    reviewer     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="content_approvals")
    action       = models.CharField(max_length=20, choices=Action.choices)
    note         = models.TextField(blank=True, default="")
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} by {self.reviewer} on {self.content_post}"


class PlatformResize(models.Model):
    """
    Derived version of a ContentPost sized for a specific platform.
    Create once → adapt automatically for multiple platforms.
    """

    class Format(models.TextChoices):
        SQUARE   = "1:1",   "Square (1:1)"
        PORTRAIT = "4:5",   "Portrait (4:5)"
        STORY    = "9:16",  "Story (9:16)"
        LANDSCAPE= "16:9",  "Landscape (16:9)"
        BANNER   = "4:1",   "Banner (4:1)"

    source_post    = models.ForeignKey(ContentPost, on_delete=models.CASCADE, related_name="resized_versions")
    target_platform = models.CharField(max_length=20, choices=ContentPost.Platform.choices)
    format         = models.CharField(max_length=10, choices=Format.choices)
    width          = models.PositiveIntegerField(default=1080)
    height         = models.PositiveIntegerField(default=1080)
    file           = models.FileField(upload_to="content_resized/%Y/%m/", null=True, blank=True)
    preview_url    = models.URLField(blank=True, default="")
    status         = models.CharField(max_length=20, default="pending")
    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("source_post", "target_platform", "format")]
        ordering = ["target_platform"]

    def __str__(self):
        return f"{self.source_post.title} → {self.target_platform} ({self.format})"

