from django.contrib import admin

from .models import ExtractionEvidence, ItemAttribute, Offer, OfferItem, PriceLine


class FullCleanModelAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.full_clean()
        super().save_model(request, obj, form, change)


@admin.register(Offer)
class OfferAdmin(FullCleanModelAdmin):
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
    readonly_fields = ("processed_at",)


@admin.register(OfferItem)
class OfferItemAdmin(FullCleanModelAdmin):
    list_display = (
        "offer",
        "item_type",
        "brand",
        "model",
        "quantity",
        "unit",
        "confidence",
    )
    list_filter = ("item_type", "brand", "unit", "confidence")
    search_fields = (
        "description",
        "brand",
        "model",
        "offer__title",
        "offer__source__external_id",
    )


@admin.register(ItemAttribute)
class ItemAttributeAdmin(FullCleanModelAdmin):
    list_display = ("item", "definition", "confidence")
    list_filter = ("definition__category", "definition", "confidence")
    search_fields = (
        "item__description",
        "item__offer__title",
        "item__offer__source__external_id",
        "definition__name",
        "definition__key",
    )


@admin.register(PriceLine)
class PriceLineAdmin(FullCleanModelAdmin):
    list_display = (
        "offer",
        "line_type",
        "description",
        "amount",
        "currency",
        "confidence",
    )
    list_filter = ("line_type", "currency", "confidence")
    search_fields = (
        "description",
        "offer__title",
        "offer__source__external_id",
    )


@admin.register(ExtractionEvidence)
class ExtractionEvidenceAdmin(FullCleanModelAdmin):
    list_display = (
        "offer",
        "field_path",
        "method",
        "confidence",
        "pipeline_version",
        "extracted_at",
    )
    list_filter = ("method", "pipeline_version", "confidence")
    search_fields = (
        "field_path",
        "omission_reason",
        "offer__title",
        "offer__source__external_id",
    )
    readonly_fields = ("extracted_at",)
