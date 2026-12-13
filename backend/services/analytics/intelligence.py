from __future__ import annotations

from collections import defaultdict
from django.conf import settings
from django.db.models import Avg, Count, Q
from apps.businesses.models import Business
from apps.imports.models import ImportBatch
from apps.reviews.models import Review, ReviewAttribute


def _apply_review_filters(qs, params):
    business_id = params.get("business_id")
    category = params.get("business_category")
    if business_id:
        qs = qs.filter(business_id=business_id)
    if category:
        qs = qs.filter(business__business_category__iexact=category)
    return qs


def get_dashboard_summary(params: dict) -> dict:
    reviews_qs = _apply_review_filters(Review.objects.all(), params)
    analyzed_qs = reviews_qs.filter(processing_status=Review.STATUS_COMPLETED)

    sentiment_counts = {
        "Positive": 0,
        "Negative": 0,
        "Neutral": 0,
        "Mixed": 0,
    }
    for row in analyzed_qs.values("overall_sentiment").annotate(count=Count("id")):
        key = row["overall_sentiment"]
        if key in sentiment_counts:
            sentiment_counts[key] = row["count"]

    attr_qs = ReviewAttribute.objects.filter(review__in=analyzed_qs)
    attr_sentiment_counts = {
        "Positive": 0,
        "Negative": 0,
        "Neutral": 0,
        "Mixed": 0,
    }
    for row in attr_qs.values("sentiment").annotate(count=Count("id")):
        key = row["sentiment"]
        if key in attr_sentiment_counts:
            attr_sentiment_counts[key] = row["count"]

    most_appreciated = list(
        attr_qs.filter(sentiment="Positive")
        .values("attribute_name")
        .annotate(count=Count("id"), avg_confidence=Avg("sentiment_confidence"))
        .order_by("-count", "attribute_name")[:8]
    )

    most_problematic = list(
        attr_qs.filter(sentiment__in=["Negative", "Mixed"])
        .values("attribute_name")
        .annotate(count=Count("id"), avg_confidence=Avg("sentiment_confidence"))
        .order_by("-count", "attribute_name")[:8]
    )

    recent_batches = list(
        ImportBatch.objects.order_by("-created_at")[:5].values(
            "id",
            "file_name",
            "status",
            "total_records",
            "successful_records",
            "failed_records",
            "created_at",
            "completed_at",
        )
    )

    recent_reviews = list(
        analyzed_qs.select_related("business")
        .order_by("-processing_date", "-created_at")[:6]
        .values(
            "id",
            "external_review_id",
            "business__business_name",
            "business__business_category",
            "star_rating",
            "overall_sentiment",
            "is_mock_analysis",
            "processing_date",
        )
    )

    return {
        "ai_provider": getattr(settings, "AI_PROVIDER", "mock"),
        "mock_reviews_count": analyzed_qs.filter(is_mock_analysis=True).count(),
        "total_businesses": Business.objects.count(),
        "total_reviews": reviews_qs.count(),
        "total_reviews_analyzed": analyzed_qs.count(),
        "pending_reviews": reviews_qs.filter(processing_status=Review.STATUS_PENDING).count(),
        "failed_reviews": reviews_qs.filter(processing_status=Review.STATUS_FAILED).count(),
        "positive_reviews": sentiment_counts["Positive"],
        "negative_reviews": sentiment_counts["Negative"],
        "neutral_reviews": sentiment_counts["Neutral"],
        "mixed_reviews": sentiment_counts["Mixed"],
        "overall_sentiment_distribution": [
            {"name": k, "value": v} for k, v in sentiment_counts.items()
        ],
        "attribute_sentiment_distribution": [
            {"name": k, "value": v} for k, v in attr_sentiment_counts.items()
        ],
        "most_appreciated_attributes": most_appreciated,
        "most_problematic_attributes": most_problematic,
        "recent_batches": recent_batches,
        "recent_reviews": recent_reviews,
    }


def get_attribute_intelligence(params: dict) -> dict:
    reviews_qs = _apply_review_filters(
        Review.objects.filter(processing_status=Review.STATUS_COMPLETED), params
    )
    attr_qs = ReviewAttribute.objects.filter(review__in=reviews_qs).select_related("review__business")

    grouped: dict[str, dict] = {}
    category_breakdown: dict[str, dict] = defaultdict(
        lambda: {"business_category": "", "total_mentions": 0, "positive": 0, "negative": 0, "neutral": 0, "mixed": 0}
    )

    for ra in attr_qs:
        name = ra.attribute_name
        if name not in grouped:
            grouped[name] = {
                "attribute_name": name,
                "parent_attribute": ra.parent_attribute or "",
                "attribute_category": ra.attribute_category or "General",
                "total_mentions": 0,
                "positive": 0,
                "negative": 0,
                "neutral": 0,
                "mixed": 0,
                "confidence_sum": 0.0,
                "improvement_areas": [],
            }
        entry = grouped[name]
        entry["total_mentions"] += 1
        entry["confidence_sum"] += ra.sentiment_confidence or 0.0
        sent_key = ra.sentiment.lower()
        if sent_key in entry:
            entry[sent_key] += 1
        if ra.recommended_improvement_area and ra.recommended_improvement_area not in entry["improvement_areas"]:
            if len(entry["improvement_areas"]) < 5:
                entry["improvement_areas"].append(ra.recommended_improvement_area)

        biz_cat = ra.review.business.business_category
        cat_entry = category_breakdown[biz_cat]
        cat_entry["business_category"] = biz_cat
        cat_entry["total_mentions"] += 1
        if sent_key in cat_entry:
            cat_entry[sent_key] += 1

    attributes_list = []
    for entry in grouped.values():
        total = entry["total_mentions"]
        attributes_list.append(
            {
                "attribute_name": entry["attribute_name"],
                "parent_attribute": entry["parent_attribute"],
                "attribute_category": entry["attribute_category"],
                "total_mentions": total,
                "positive": entry["positive"],
                "negative": entry["negative"],
                "neutral": entry["neutral"],
                "mixed": entry["mixed"],
                "avg_confidence": round(entry["confidence_sum"] / total, 3) if total else 0.0,
                "positive_rate": round((entry["positive"] / total) * 100, 1) if total else 0.0,
                "improvement_areas": entry["improvement_areas"],
            }
        )

    attributes_list.sort(key=lambda x: (-x["total_mentions"], x["attribute_name"]))

    return {
        "attributes": attributes_list,
        "category_breakdown": sorted(
            category_breakdown.values(), key=lambda x: -x["total_mentions"]
        ),
    }


def get_sentiment_trends(params: dict) -> dict:
    reviews_qs = _apply_review_filters(
        Review.objects.filter(
            processing_status=Review.STATUS_COMPLETED,
            review_date__isnull=False,
        ),
        params,
    )

    by_date: dict[str, dict] = {}
    for row in (
        reviews_qs.values("review_date", "overall_sentiment")
        .annotate(count=Count("id"))
        .order_by("review_date")
    ):
        date_str = row["review_date"].isoformat()
        if date_str not in by_date:
            by_date[date_str] = {
                "date": date_str,
                "Positive": 0,
                "Negative": 0,
                "Neutral": 0,
                "Mixed": 0,
                "total": 0,
            }
        sent = row["overall_sentiment"]
        if sent in by_date[date_str]:
            by_date[date_str][sent] += row["count"]
        by_date[date_str]["total"] += row["count"]

    return {"trends": list(by_date.values())}
