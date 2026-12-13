from __future__ import annotations

import json
from typing import Sequence
from apps.attributes.models import AttributeDefinition
from apps.reviews.models import Review

SYSTEM_PROMPT = """You are an enterprise Customer Experience & Google Business Profile (GBP) Review Intelligence Analyst.
Your task is to perform a two-level analysis on a customer review and return STRICT valid JSON matching the required schema.

CRITICAL RULES:
1. LEVEL 1 (Review-Level): Analyze the complete review context. Star rating is supporting context ONLY, NOT the primary determinant (e.g., a 5-star review can still contain a complaint or mixed feedback).
2. LEVEL 2 (Attribute-Level): Identify every explicitly or implicitly mentioned attribute from the review.
3. Each identified attribute MUST receive its own independent sentiment classification (Positive, Negative, Neutral, or Mixed).
4. NEVER assign sentiment to an attribute that is NOT mentioned or implied in the review.
5. NEVER invent or hallucinate customer feedback.
6. Detect sarcasm, irony, and nuanced contextual meaning.
7. Preserve exact supporting quotes from the review in `evidence_text`.
8. Return `"attributes": []` if no relevant attribute is identifiable.
9. `overall_confidence` and `confidence` are model estimates (0.0 to 1.0), not statistically calibrated probabilities.
10. Output ONLY raw JSON (no markdown fences, no commentary)."""


def build_review_prompt(review: Review, configured_attributes: Sequence[AttributeDefinition]) -> str:
    attr_catalog = [
        {
            "attribute_name": attr.attribute_name,
            "parent_attribute": attr.parent_attribute.attribute_name if attr.parent_attribute else "",
            "attribute_category": attr.attribute_category,
            "description": attr.description,
        }
        for attr in configured_attributes
    ]

    schema_example = {
        "overall_sentiment": "Positive | Negative | Neutral | Mixed",
        "overall_confidence": 0.90,
        "customer_experience": "Concise 1-2 sentence summary of overall customer experience.",
        "key_topics": ["Topic 1", "Topic 2"],
        "positive_aspects": ["Positive point 1"],
        "negative_aspects": ["Negative point 1"],
        "customer_intent": "e.g. Praise service / Report complaint / Suggest improvement",
        "complaint_category": "e.g. Pricing / Cleanliness / None",
        "ai_analysis": "Detailed contextual analysis including any sarcasm or rating vs text contrast.",
        "attributes": [
            {
                "attribute_name": "Exact attribute name from configured list or newly detected relevant attribute",
                "parent_attribute": "Parent attribute name or empty string",
                "attribute_category": "Category e.g. Service, Product, Hygiene, Value, Operations",
                "sentiment": "Positive | Negative | Neutral | Mixed",
                "confidence": 0.92,
                "customer_feedback": "Factual summary of what the customer said about this attribute.",
                "evidence_text": "Exact substring from the review text",
                "importance": "High | Medium | Low",
                "recommended_improvement_area": "Actionable suggestion if Negative/Mixed, else null",
            }
        ],
    }

    return (
        f"Business Name: {review.business.business_name}\n"
        f"Business Category: {review.business.business_category}\n"
        f"Star Rating (supporting context only): {review.star_rating}/5\n"
        f"Review Text:\n\"\"\"\n{review.review_text}\n\"\"\"\n\n"
        f"Configured Attributes for '{review.business.business_category}':\n"
        f"{json.dumps(attr_catalog, indent=2)}\n\n"
        f"Required JSON Schema:\n{json.dumps(schema_example, indent=2)}\n"
    )
