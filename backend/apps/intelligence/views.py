from __future__ import annotations

import logging
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.businesses.models import Business
from apps.imports.models import ImportBatch
from apps.imports.tasks import analyze_review_task
from apps.reviews.models import Review
from services.analytics.intelligence import (
    get_attribute_intelligence,
    get_dashboard_summary,
    get_sentiment_trends,
)

logger = logging.getLogger(__name__)


class TriggerAnalysisAPIView(APIView):
    def post(self, request):
        review_ids = request.data.get("review_ids")
        batch_id = request.data.get("batch_id")
        business_id = request.data.get("business_id")
        sync_mode = bool(request.data.get("sync", False)) or getattr(
            settings, "CELERY_TASK_ALWAYS_EAGER", False
        )

        qs = Review.objects.filter(
            processing_status__in=[Review.STATUS_PENDING, Review.STATUS_FAILED]
        )

        if review_ids is not None:
            if not isinstance(review_ids, list) or not all(isinstance(x, int) for x in review_ids):
                return Response(
                    {"error": True, "detail": "review_ids must be a list of integer IDs."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if len(review_ids) == 0 or not Review.objects.filter(id__in=review_ids).exists():
                return Response(
                    {"error": True, "detail": "No matching reviews found for the provided review_ids."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            qs = qs.filter(id__in=review_ids)

        if batch_id is not None:
            if not isinstance(batch_id, int):
                return Response(
                    {"error": True, "detail": "batch_id must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not ImportBatch.objects.filter(id=batch_id).exists():
                return Response(
                    {"error": True, "detail": f"ImportBatch {batch_id} not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            qs = qs.filter(import_batch_id=batch_id)

        if business_id is not None:
            if not isinstance(business_id, int):
                return Response(
                    {"error": True, "detail": "business_id must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not Business.objects.filter(id=business_id).exists():
                return Response(
                    {"error": True, "detail": f"Business {business_id} not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            qs = qs.filter(business_id=business_id)

        target_ids = list(qs.values_list("id", flat=True))
        if not target_ids:
            return Response(
                {"queued": 0, "processed": 0, "detail": "No pending or failed reviews matched."},
                status=status.HTTP_200_OK,
            )

        if sync_mode:
            results = []
            for rid in target_ids:
                res = analyze_review_task.apply(args=[rid]).get()
                results.append(res)
            return Response(
                {"queued": len(target_ids), "processed": len(results), "results": results},
                status=status.HTTP_200_OK,
            )

        dispatched = 0
        for rid in target_ids:
            try:
                analyze_review_task.delay(rid)
                dispatched += 1
            except Exception as exc:
                logger.warning("Celery broker unavailable while dispatching review %s: %s", rid, exc)
                break

        return Response(
            {"queued": dispatched, "total_matched": len(target_ids)},
            status=status.HTTP_202_ACCEPTED,
        )


class IntelligenceSummaryAPIView(APIView):
    def get(self, request):
        return Response(get_dashboard_summary(request.query_params))


class AttributeIntelligenceAPIView(APIView):
    def get(self, request):
        return Response(get_attribute_intelligence(request.query_params))


class IntelligenceTrendsAPIView(APIView):
    def get(self, request):
        return Response(get_sentiment_trends(request.query_params))
