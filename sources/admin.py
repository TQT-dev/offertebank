from django.contrib import admin

from .models import SourceRecord


@admin.register(SourceRecord)
class SourceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "source_type",
        "external_id",
        "source_status",
        "import_status",
        "attempt_count",
        "published_at",
        "modified_at",
        "last_synced_at",
    )
    list_filter = ("source_type", "source_status", "import_status")
    search_fields = ("external_id", "canonical_url")
    readonly_fields = (
        "attempt_count",
        "published_at",
        "modified_at",
        "last_synced_at",
    )
