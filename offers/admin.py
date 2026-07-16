from django.contrib import admin

from .models import ExtractionEvidence, Offer, OfferItem, PriceLine


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "status",
        "category",
        "currency",
        "country",
        "pipeline_version",
        "processed_at",
    )
    list_filter = ("status", "category", "currency", "country", "pipeline_version")
    search_fields = ("title", "summary", "source__external_id")


admin.site.register(OfferItem)
admin.site.register(PriceLine)
admin.site.register(ExtractionEvidence)
