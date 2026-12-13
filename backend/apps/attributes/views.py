from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import AttributeDefinition
from .serializers import AttributeDefinitionSerializer
from .seed_data import DEFAULT_CATEGORY_ATTRIBUTES, seed_default_attributes


class AttributeDefinitionViewSet(viewsets.ModelViewSet):
    serializer_class = AttributeDefinitionSerializer
    filterset_fields = ["business_category", "is_active", "is_system_defined", "business"]
    search_fields = ["attribute_name", "business_category", "description", "attribute_category"]
    ordering_fields = ["business_category", "attribute_name", "created_at"]

    def get_queryset(self):
        return AttributeDefinition.objects.select_related("parent_attribute", "business").all()

    @action(detail=False, methods=["get"], url_path="categories")
    def categories(self, request):
        """Return all configured business categories (seeded + custom)."""
        db_categories = set(
            AttributeDefinition.objects.values_list("business_category", flat=True).distinct()
        )
        all_categories = sorted(db_categories | set(DEFAULT_CATEGORY_ATTRIBUTES.keys()))
        return Response({"categories": all_categories})

    @action(detail=False, methods=["post"], url_path="seed")
    def seed(self, request):
        """Idempotently seed default category attributes."""
        created_count = seed_default_attributes()
        return Response({"seeded_created": created_count})
