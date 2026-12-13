from django.contrib import admin
from .models import Business


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ("business_name", "brand_name", "business_category", "location", "created_at")
    search_fields = ("business_name", "brand_name", "business_category")
    list_filter = ("business_category",)
