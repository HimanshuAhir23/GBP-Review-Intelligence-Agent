from rest_framework import serializers
from .models import ImportBatch


class ImportBatchSerializer(serializers.ModelSerializer):
    progress_percent = serializers.SerializerMethodField()

    class Meta:
        model = ImportBatch
        fields = [
            "id",
            "file_name",
            "total_records",
            "processed_records",
            "successful_records",
            "failed_records",
            "skipped_duplicates",
            "status",
            "progress_percent",
            "error_summary",
            "celery_task_id",
            "created_at",
            "completed_at",
        ]
        read_only_fields = fields

    def get_progress_percent(self, obj: ImportBatch) -> float:
        if obj.total_records == 0:
            return 100.0 if obj.status in (ImportBatch.STATUS_COMPLETED, ImportBatch.STATUS_FAILED) else 0.0
        # processed_records tracks AI-analyzed + validation-failed/skipped
        done = obj.processed_records + obj.failed_records
        return min(100.0, round((done / obj.total_records) * 100, 1))


class ImportUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
