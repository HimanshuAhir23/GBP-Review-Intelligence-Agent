from __future__ import annotations

import logging
from django.conf import settings
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from .excel_parser import ExcelValidationError
from .models import ImportBatch
from .serializers import ImportBatchSerializer, ImportUploadSerializer
from .services import create_import_batch_from_excel, preview_excel_upload
from .tasks import process_import_batch_task

logger = logging.getLogger(__name__)


class ImportBatchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ImportBatchSerializer
    queryset = ImportBatch.objects.all().order_by("-created_at")
    filterset_fields = ["status"]
    search_fields = ["file_name"]

    @action(detail=True, methods=["get"], url_path="status")
    def batch_status(self, request, pk=None):
        batch = self.get_object()
        serializer = self.get_serializer(batch)
        return Response(serializer.data)


class ExcelPreviewAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = ImportUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded_file = serializer.validated_data["file"]
        try:
            preview = preview_excel_upload(uploaded_file)
        except ExcelValidationError as exc:
            return Response(
                {"error": True, "detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(preview, status=status.HTTP_200_OK)


class ExcelImportAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = ImportUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded_file = serializer.validated_data["file"]
        try:
            batch = create_import_batch_from_excel(uploaded_file)
        except ExcelValidationError as exc:
            return Response(
                {"error": True, "detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if batch.status == ImportBatch.STATUS_PENDING:
            if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
                process_import_batch_task.apply(args=[batch.id])
                batch.refresh_from_db()
            else:
                try:
                    async_res = process_import_batch_task.delay(batch.id)
                    batch.celery_task_id = async_res.id or ""
                    batch.save(update_fields=["celery_task_id"])
                except Exception as exc:
                    logger.warning("Celery broker unavailable (%s); batch #%s remains pending.", exc, batch.id)

        return Response(
            ImportBatchSerializer(batch).data,
            status=status.HTTP_202_ACCEPTED,
        )
