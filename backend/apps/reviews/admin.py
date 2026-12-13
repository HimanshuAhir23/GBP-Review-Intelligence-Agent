from django.contrib import admin
from .models import Review, ReviewAttribute


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "external_review_id",
        "business",
        "star_rating",
        "overall_sentiment",
        "processing_status",
        "review_date",
    )
    list_filter = ("overall_sentiment", "processing_status", "star_rating")
    search_fields = ("external_review_id", "review_text", "reviewer_name")


@admin.register(ReviewAttribute)
class ReviewAttributeAdmin(admin.ModelAdmin):
    list_display = ("review", "attribute_name", "sentiment", "sentiment_confidence", "attribute_importance")
    list_filter = ("sentiment", "attribute_importance")
    search_fields = ("attribute_name", "customer_feedback", "evidence_text")
