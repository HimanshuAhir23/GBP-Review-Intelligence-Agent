from django.contrib import admin
from .models import ImportBatch


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "file_name",
        "status",
        "total_records",
        "successful_records",
        "failed_records",
        "created_at",
    )
    list_filter = ("status",)
