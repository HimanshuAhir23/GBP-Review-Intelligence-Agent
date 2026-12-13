from django.db.models import Count
from rest_framework import viewsets
from .models import Business
from .serializers import BusinessSerializer


class BusinessViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessSerializer
    filterset_fields = ["business_category"]
    search_fields = ["business_name", "brand_name", "business_category", "location"]
    ordering_fields = ["business_name", "created_at", "review_count"]

    def get_queryset(self):
        return Business.objects.annotate(review_count=Count("reviews")).order_by("business_name")
