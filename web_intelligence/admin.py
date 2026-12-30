from django.contrib import admin

from .models import WebExtract, WebSearch


@admin.register(WebSearch)
class WebSearchAdmin(admin.ModelAdmin):
    list_display = ("objective", "result_count", "created_at", "created_by")
    list_filter = ("created_at",)
    search_fields = ("objective",)


@admin.register(WebExtract)
class WebExtractAdmin(admin.ModelAdmin):
    list_display = ("url", "title", "content_length", "created_at", "created_by")
    list_filter = ("created_at",)
    search_fields = ("url", "title", "objective")
