from rest_framework import serializers

from .models import VideoClip, VideoProject


class VideoClipSerializer(serializers.ModelSerializer):
    class Meta:
        model = VideoClip
        fields = ("id", "clip_type", "source_url", "text", "start_time", "duration", "trim_start", "style", "order", "transition")


class VideoProjectSerializer(serializers.ModelSerializer):
    clips = VideoClipSerializer(many=True, read_only=True)

    class Meta:
        model = VideoProject
        fields = ("id", "title", "width", "height", "duration", "background_color", "metadata", "status", "clips", "updated_at")
