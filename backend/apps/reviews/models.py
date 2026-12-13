from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from apps.attributes.models import AttributeDefinition
from apps.businesses.models import Business
from apps.imports.models import ImportBatch


class Review(models.Model):
    SENTIMENT_POSITIVE = "Positive"
    SENTIMENT_NEGATIVE = "Negative"
    SENTIMENT_NEUTRAL = "Neutral"
    SENTIMENT_MIXED = "Mixed"

    SENTIMENT_CHOICES = [
        (SENTIMENT_POSITIVE, "Positive"),
        (SENTIMENT_NEGATIVE, "Negative"),
        (SENTIMENT_NEUTRAL, "Neutral"),
        (SENTIMENT_MIXED, "Mixed"),
    ]

    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"

    PROCESSING_STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_FAILED, "Failed"),
    ]

    external_review_id = models.CharField(max_length=128, unique=True, db_index=True)
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    import_batch = models.ForeignKey(
        ImportBatch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviews",
    )
    reviewer_name = models.CharField(max_length=255, blank=True, default="")
    review_text = models.TextField()
    star_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        db_index=True,
    )
    review_date = models.DateField(null=True, blank=True, db_index=True)
    raw_source_data = models.JSONField(default=dict, blank=True)

    # Level 1: Review-level AI analysis
    overall_sentiment = models.CharField(
        max_length=20,
        choices=SENTIMENT_CHOICES,
        blank=True,
        default="",
        db_index=True,
    )
    overall_sentiment_score = models.FloatField(null=True, blank=True)
    customer_experience = models.TextField(blank=True, default="")
    key_topics = models.JSONField(default=list, blank=True)
    positive_aspects = models.JSONField(default=list, blank=True)
    negative_aspects = models.JSONField(default=list, blank=True)
    customer_intent = models.CharField(max_length=255, blank=True, default="")
    complaint_category = models.CharField(max_length=255, blank=True, default="")
    ai_analysis = models.TextField(blank=True, default="")
    analysis_provider = models.CharField(max_length=50, blank=True, default="")
    is_mock_analysis = models.BooleanField(default=False)

    processing_status = models.CharField(
        max_length=20,
        choices=PROCESSING_STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    processing_error = models.TextField(blank=True, default="")
    processing_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reviews"
        ordering = ["-review_date", "-created_at"]
        indexes = [
            models.Index(fields=["business", "overall_sentiment"]),
            models.Index(fields=["processing_status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.external_review_id} ({self.business.business_name})"


class ReviewAttribute(models.Model):
    IMPORTANCE_HIGH = "High"
    IMPORTANCE_MEDIUM = "Medium"
    IMPORTANCE_LOW = "Low"

    IMPORTANCE_CHOICES = [
        (IMPORTANCE_HIGH, "High"),
        (IMPORTANCE_MEDIUM, "Medium"),
        (IMPORTANCE_LOW, "Low"),
    ]

    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name="attributes",
    )
    attribute_definition = models.ForeignKey(
        AttributeDefinition,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="review_attributes",
    )
    attribute_name = models.CharField(max_length=150, db_index=True)
    parent_attribute = models.CharField(max_length=150, blank=True, default="")
    attribute_category = models.CharField(max_length=100, blank=True, default="")
    sentiment = models.CharField(
        max_length=20,
        choices=Review.SENTIMENT_CHOICES,
        db_index=True,
    )
    sentiment_confidence = models.FloatField(default=0.0)
    customer_feedback = models.TextField(blank=True, default="")
    evidence_text = models.TextField(blank=True, default="")
    attribute_importance = models.CharField(
        max_length=20,
        choices=IMPORTANCE_CHOICES,
        default=IMPORTANCE_MEDIUM,
    )
    recommended_improvement_area = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "review_attributes"
        ordering = ["id"]
        indexes = [
            models.Index(fields=["attribute_name", "sentiment"]),
        ]

    def __str__(self) -> str:
        return f"{self.review.external_review_id} | {self.attribute_name}: {self.sentiment}"
