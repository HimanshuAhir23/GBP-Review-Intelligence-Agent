from rest_framework import serializers
from .models import Review, ReviewAttribute


class ReviewAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewAttribute
        fields = [
            "id",
            "attribute_definition",
            "attribute_name",
            "parent_attribute",
            "attribute_category",
            "sentiment",
            "sentiment_confidence",
            "customer_feedback",
            "evidence_text",
            "attribute_importance",
            "recommended_improvement_area",
            "created_at",
        ]


class ReviewListSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.business_name", read_only=True)
    business_category = serializers.CharField(source="business.business_category", read_only=True)
    brand_name = serializers.CharField(source="business.brand_name", read_only=True)
    attribute_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Review
        fields = [
            "id",
            "external_review_id",
            "business",
            "business_name",
            "brand_name",
            "business_category",
            "reviewer_name",
            "review_text",
            "star_rating",
            "review_date",
            "overall_sentiment",
            "overall_sentiment_score",
            "processing_status",
            "is_mock_analysis",
            "processing_date",
            "attribute_count",
            "created_at",
        ]


class ReviewDetailSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.business_name", read_only=True)
    business_category = serializers.CharField(source="business.business_category", read_only=True)
    brand_name = serializers.CharField(source="business.brand_name", read_only=True)
    location = serializers.CharField(source="business.location", read_only=True)
    attributes = ReviewAttributeSerializer(many=True, read_only=True)

    class Meta:
        model = Review
        fields = [
            "id",
            "external_review_id",
            "business",
            "business_name",
            "brand_name",
            "business_category",
            "location",
            "import_batch",
            "reviewer_name",
            "review_text",
            "star_rating",
            "review_date",
            "raw_source_data",
            "overall_sentiment",
            "overall_sentiment_score",
            "customer_experience",
            "key_topics",
            "positive_aspects",
            "negative_aspects",
            "customer_intent",
            "complaint_category",
            "ai_analysis",
            "analysis_provider",
            "is_mock_analysis",
            "processing_status",
            "processing_error",
            "processing_date",
            "attributes",
            "created_at",
        ]
