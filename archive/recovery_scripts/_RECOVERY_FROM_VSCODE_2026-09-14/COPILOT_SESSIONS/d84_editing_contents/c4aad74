from rest_framework import serializers

from .services.security import UnsafeURL, validate_public_url


class SearchSerializer(serializers.Serializer):
    objective = serializers.CharField(max_length=500, trim_whitespace=True)
    search_queries = serializers.ListField(
        child=serializers.CharField(max_length=200, trim_whitespace=True),
        required=False,
        allow_empty=True,
        max_length=5,
    )


class ExtractSerializer(serializers.Serializer):
    url = serializers.URLField(max_length=2048)
    objective = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate_url(self, value):
        try:
            return validate_public_url(value)
        except UnsafeURL as exc:
            raise serializers.ValidationError(str(exc)) from exc