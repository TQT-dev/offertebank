from django.contrib import admin

from .models import AttributeDefinition, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "is_active", "is_fallback")
    list_filter = ("is_active", "is_fallback")
    search_fields = ("name", "slug")


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(admin.ModelAdmin):
    list_display = ("name", "key", "category", "data_type", "unit")
    list_filter = ("category", "data_type")
    search_fields = ("name", "key")
