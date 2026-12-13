from __future__ import annotations

import logging
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from apps.attributes.models import AttributeDefinition
from apps.reviews.models import Review, ReviewAttribute
from .exceptions import InvalidAIResponseError
from .providers import BaseAIProvider, get_ai_provider
from .schemas import ReviewAnalysisResult

logger = logging.getLogger(__name__)


def get_configured_attributes_for_review(review: Review) -> list[AttributeDefinition]:
    """Return active category-wide and business-specific custom attributes."""
    return list(
        AttributeDefinition.objects.select_related("parent_attribute")
        .filter(
            is_active=True,
            business_category__iexact=review.business.business_category,
        )
        .filter(Q(business__isnull=True) | Q(business=review.business))
        .order_by("attribute_name")
    )


def analyze_review_with_retries(
    review: Review,
    provider: BaseAIProvider | None = None,
    max_format_retries: int | None = None,
) -> tuple[ReviewAnalysisResult, BaseAIProvider]:
    active_provider = provider or get_ai_provider()
    configured_attrs = get_configured_attributes_for_review(review)
    retries = getattr(settings, "AI_MAX_RETRIES", 2) if max_format_retries is None else max_format_retries

    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            result = active_provider.analyze(review, configured_attrs)
            return result, active_provider
        except InvalidAIResponseError as exc:
            last_exc = exc
            logger.warning(
                "Malformed AI response on attempt %d/%d for review %s: %s",
                attempt + 1,
                retries + 1,
                review.external_review_id,
                exc,
            )
    raise last_exc  # type: ignore[misc]


def analyze_and_persist_review(
    review: Review,
    provider: BaseAIProvider | None = None,
) -> Review:
    """Run two-level AI analysis and persist Level 1 + Level 2 results atomically."""
    configured_attrs = get_configured_attributes_for_review(review)
    attr_lookup = {a.attribute_name.lower(): a for a in configured_attrs}

    result, active_provider = analyze_review_with_retries(review, provider=provider)

    with transaction.atomic():
        review.overall_sentiment = result.overall_sentiment
        review.overall_sentiment_score = result.overall_confidence
        review.customer_experience = result.customer_experience
        review.key_topics = result.key_topics
        review.positive_aspects = result.positive_aspects
        review.negative_aspects = result.negative_aspects
        review.customer_intent = result.customer_intent
        review.complaint_category = result.complaint_category
        review.ai_analysis = result.ai_analysis
        review.analysis_provider = active_provider.provider_name
        review.is_mock_analysis = active_provider.is_mock
        review.processing_status = Review.STATUS_COMPLETED
        review.processing_error = ""
        review.processing_date = timezone.now()
        review.save(
            update_fields=[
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
            ]
        )

        # Replace any prior partial attributes cleanly
        review.attributes.all().delete()
        attr_rows = []
        for item in result.attributes:
            matched_def = attr_lookup.get(item.attribute_name.lower())
            parent_name = item.parent_attribute or ""
            if not parent_name and matched_def and matched_def.parent_attribute:
                parent_name = matched_def.parent_attribute.attribute_name

            attr_rows.append(
                ReviewAttribute(
                    review=review,
                    attribute_definition=matched_def,
                    attribute_name=item.attribute_name,
                    parent_attribute=parent_name,
                    attribute_category=item.attribute_category
                    or (matched_def.attribute_category if matched_def else "General"),
                    sentiment=item.sentiment,
                    sentiment_confidence=item.confidence,
                    customer_feedback=item.customer_feedback,
                    evidence_text=item.evidence_text,
                    attribute_importance=item.importance,
                    recommended_improvement_area=item.recommended_improvement_area,
                )
            )
        if attr_rows:
            ReviewAttribute.objects.bulk_create(attr_rows)

    return review
