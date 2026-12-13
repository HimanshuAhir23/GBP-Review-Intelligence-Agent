from django.contrib import admin
from .models import AttributeDefinition


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(admin.ModelAdmin):
    list_display = (
        "attribute_name",
        "business_category",
        "parent_attribute",
        "attribute_category",
        "is_system_defined",
        "is_active",
    )
    list_filter = ("business_category", "is_system_defined", "is_active")
    search_fields = ("attribute_name", "business_category", "description")
