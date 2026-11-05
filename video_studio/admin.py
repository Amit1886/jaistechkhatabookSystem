from django.contrib import admin

from .models import VideoClip, VideoProject


@admin.register(VideoProject)
class VideoProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "status", "duration", "updated_at")
    list_filter = ("status",)


@admin.register(VideoClip)
class VideoClipAdmin(admin.ModelAdmin):
    list_display = ("project", "clip_type", "start_time", "duration", "order")
