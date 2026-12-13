from django.db.models import Count
from django_filters import rest_framework as filters
from rest_framework import viewsets
from .models import Review
from .serializers import ReviewDetailSerializer, ReviewListSerializer


class ReviewFilter(filters.FilterSet):
    business_category = filters.CharFilter(
        field_name="business__business_category", lookup_expr="iexact"
    )
    business_name = filters.CharFilter(
        field_name="business__business_name", lookup_expr="icontains"
    )
    date_from = filters.DateFilter(field_name="review_date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="review_date", lookup_expr="lte")

    class Meta:
        model = Review
        fields = [
            "business",
            "overall_sentiment",
            "processing_status",
            "star_rating",
            "business_category",
            "import_batch",
        ]


class ReviewViewSet(viewsets.ReadOnlyModelViewSet):
    filterset_class = ReviewFilter
    search_fields = [
        "external_review_id",
        "review_text",
        "reviewer_name",
        "business__business_name",
        "customer_experience",
    ]
    ordering_fields = ["review_date", "star_rating", "created_at", "overall_sentiment_score"]

    def get_queryset(self):
        return (
            Review.objects.select_related("business", "import_batch")
            .prefetch_related("attributes")
            .annotate(attribute_count=Count("attributes"))
            .order_by("-review_date", "-created_at")
        )

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ReviewDetailSerializer
        return ReviewListSerializer
