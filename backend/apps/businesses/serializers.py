from rest_framework import serializers
from .models import Business


class BusinessSerializer(serializers.ModelSerializer):
    review_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Business
        fields = [
            "id",
            "business_name",
            "brand_name",
            "business_category",
            "description",
            "location",
            "review_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "review_count"]
