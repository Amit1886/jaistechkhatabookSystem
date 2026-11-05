from django.db import models


class WebSearch(models.Model):
    objective = models.CharField(max_length=500)
    search_queries = models.JSONField(default=list, blank=True)
    result_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="web_searches",
    )

    class Meta:
        ordering = ["-created_at"]


class WebExtract(models.Model):
    url = models.URLField(max_length=2048)
    objective = models.CharField(max_length=500, blank=True)
    title = models.CharField(max_length=500, blank=True)
    content_length = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="web_extracts",
    )

    class Meta:
        ordering = ["-created_at"]
