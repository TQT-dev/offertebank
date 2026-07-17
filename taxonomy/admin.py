from django.contrib import admin

from .models import AttributeDefinition, Category


class FullCleanModelAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.full_clean()
        super().save_model(request, obj, form, change)


@admin.register(Category)
class CategoryAdmin(FullCleanModelAdmin):
    list_display = ("name", "slug", "parent", "is_active", "is_fallback")
    list_filter = ("is_active", "is_fallback")
    search_fields = ("name", "slug")


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(FullCleanModelAdmin):
    list_display = ("name", "key", "category", "data_type", "unit")
    list_filter = ("category", "data_type")
    search_fields = ("name", "key")
