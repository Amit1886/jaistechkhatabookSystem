from rest_framework import serializers

from .models import VideoClip, VideoProject, VideoStudioAsset


class VideoClipSerializer(serializers.ModelSerializer):
    class Meta:
        model = VideoClip
        fields = ("id", "clip_type", "source_url", "text", "start_time", "duration", "trim_start", "style", "order", "transition")


class VideoProjectSerializer(serializers.ModelSerializer):
    clips = VideoClipSerializer(many=True, read_only=True)

    class Meta:
        model = VideoProject
        fields = ("id", "title", "width", "height", "duration", "background_color", "metadata", "status", "clips", "updated_at")


class VideoStudioAssetSerializer(serializers.ModelSerializer):
    """Public editor representation; storage names and filesystem paths stay private."""

    url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()
    name = serializers.CharField(source="original_name", read_only=True)
    size = serializers.IntegerField(source="size_bytes", read_only=True)
    project_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = VideoStudioAsset
        fields = (
            "id", "name", "asset_type", "url", "thumbnail_url", "mime_type",
            "width", "height", "duration", "size", "project_id", "created_at",
            "waveform_peaks",
        )

    def get_url(self, obj):
        return obj.file.url if obj.file else ""

    def get_thumbnail_url(self, obj):
        if obj.thumbnail:
            return obj.thumbnail.url
        # Images can safely use the original file as their thumbnail.
        return obj.file.url if obj.asset_type == "image" and obj.file else ""
