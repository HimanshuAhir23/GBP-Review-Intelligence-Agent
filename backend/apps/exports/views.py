from __future__ import annotations

import datetime
from django.http import HttpResponse
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.views import APIView
from apps.businesses.models import Business
from apps.reviews.models import Review
from .excel_exporter import build_export_workbook_bytes

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _filtered_reviews(query_params):
    qs = Review.objects.select_related("business").prefetch_related("attributes").order_by(
        "-review_date", "-created_at"
    )
    business_id = query_params.get("business_id")
    category = query_params.get("business_category")
    sentiment = query_params.get("overall_sentiment")
    date_from = query_params.get("date_from")
    date_to = query_params.get("date_to")

    if business_id is not None and business_id != "":
        try:
            biz_pk = int(business_id)
        except (TypeError, ValueError):
            raise ValidationError({"business_id": "business_id must be a valid integer."})
        if not Business.objects.filter(id=biz_pk).exists():
            raise NotFound({"business_id": f"Business {biz_pk} not found."})
        qs = qs.filter(business_id=biz_pk)

    if category:
        qs = qs.filter(business__business_category__iexact=category)
    if sentiment:
        qs = qs.filter(overall_sentiment__iexact=sentiment)

    parsed_from = None
    parsed_to = None
    if date_from:
        try:
            parsed_from = datetime.date.fromisoformat(date_from)
        except ValueError:
            raise ValidationError({"date_from": "Invalid date format. Use YYYY-MM-DD."})
        qs = qs.filter(review_date__gte=parsed_from)

    if date_to:
        try:
            parsed_to = datetime.date.fromisoformat(date_to)
        except ValueError:
            raise ValidationError({"date_to": "Invalid date format. Use YYYY-MM-DD."})
        qs = qs.filter(review_date__lte=parsed_to)

    if parsed_from and parsed_to and parsed_from > parsed_to:
        raise ValidationError({"date_range": "date_from cannot be after date_to."})

    return qs


class FullWorkbookExportAPIView(APIView):
    def get(self, request):
        content = build_export_workbook_bytes(
            _filtered_reviews(request.query_params),
            include_reviews=True,
            include_attributes=True,
        )
        response = HttpResponse(content, content_type=XLSX_CONTENT_TYPE, status=status.HTTP_200_OK)
        response["Content-Disposition"] = 'attachment; filename="gbp_review_intelligence_report.xlsx"'
        return response


class ReviewSummaryExportAPIView(APIView):
    def get(self, request):
        content = build_export_workbook_bytes(
            _filtered_reviews(request.query_params),
            include_reviews=True,
            include_attributes=False,
        )
        response = HttpResponse(content, content_type=XLSX_CONTENT_TYPE, status=status.HTTP_200_OK)
        response["Content-Disposition"] = 'attachment; filename="gbp_review_summary.xlsx"'
        return response


class AttributeSentimentExportAPIView(APIView):
    def get(self, request):
        content = build_export_workbook_bytes(
            _filtered_reviews(request.query_params),
            include_reviews=False,
            include_attributes=True,
        )
        response = HttpResponse(content, content_type=XLSX_CONTENT_TYPE, status=status.HTTP_200_OK)
        response["Content-Disposition"] = 'attachment; filename="gbp_attribute_sentiment.xlsx"'
        return response
