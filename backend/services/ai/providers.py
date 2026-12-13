from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Sequence
from django.conf import settings
from pydantic import ValidationError
from apps.attributes.models import AttributeDefinition
from apps.reviews.models import Review
from .exceptions import InvalidAIResponseError, TransientAIError
from .prompts import SYSTEM_PROMPT, build_review_prompt
from .schemas import AttributeAnalysisItem, ReviewAnalysisResult

logger = logging.getLogger(__name__)


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _parse_and_validate_json(raw_text: str) -> ReviewAnalysisResult:
    cleaned = _strip_json_fences(raw_text)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise InvalidAIResponseError(f"Malformed JSON from AI provider: {exc}") from exc

    try:
        return ReviewAnalysisResult.model_validate(payload)
    except ValidationError as exc:
        raise InvalidAIResponseError(f"AI JSON failed schema validation: {exc}") from exc


class BaseAIProvider(ABC):
    provider_name: str = "base"
    is_mock: bool = False

    @abstractmethod
    def analyze(
        self,
        review: Review,
        configured_attributes: Sequence[AttributeDefinition],
    ) -> ReviewAnalysisResult:
        """Analyze a review and return a validated ReviewAnalysisResult."""


class GeminiProvider(BaseAIProvider):
    provider_name = "gemini"
    is_mock = False

    def __init__(self, api_key: str, model_name: str, timeout: int = 45):
        if not api_key:
            raise InvalidAIResponseError("GEMINI_API_KEY is not configured.")
        self.api_key = api_key
        self.model_name = model_name
        self.timeout = timeout

    def analyze(
        self,
        review: Review,
        configured_attributes: Sequence[AttributeDefinition],
    ) -> ReviewAnalysisResult:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        prompt = build_review_prompt(review, configured_attributes)

        try:
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            raw_text = response.text or ""
        except Exception as exc:
            msg = str(exc).lower()
            if any(k in msg for k in ("429", "rate", "timeout", "503", "500", "unavailable", "connection")):
                raise TransientAIError(f"Gemini transient error: {exc}") from exc
            raise InvalidAIResponseError(f"Gemini request failed: {exc}") from exc

        return _parse_and_validate_json(raw_text)


class OpenAIProvider(BaseAIProvider):
    provider_name = "openai"
    is_mock = False

    def __init__(self, api_key: str, model_name: str, timeout: int = 45):
        if not api_key:
            raise InvalidAIResponseError("OPENAI_API_KEY is not configured.")
        self.api_key = api_key
        self.model_name = model_name
        self.timeout = timeout

    def analyze(
        self,
        review: Review,
        configured_attributes: Sequence[AttributeDefinition],
    ) -> ReviewAnalysisResult:
        from openai import APIConnectionError, APITimeoutError, OpenAI, RateLimitError

        client = OpenAI(api_key=self.api_key, timeout=self.timeout)
        prompt = build_review_prompt(review, configured_attributes)

        try:
            completion = client.chat.completions.create(
                model=self.model_name,
                response_format={"type": "json_object"},
                temperature=0.1,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
            raw_text = completion.choices[0].message.content or ""
        except (RateLimitError, APITimeoutError, APIConnectionError) as exc:
            raise TransientAIError(f"OpenAI transient error: {exc}") from exc
        except Exception as exc:
            raise InvalidAIResponseError(f"OpenAI request failed: {exc}") from exc

        return _parse_and_validate_json(raw_text)


class MockDemoProvider(BaseAIProvider):
    """Clearly labeled deterministic demo/mock analyzer for testing without paid API keys."""

    provider_name = "mock-demo"
    is_mock = True

    # Keyword cues per attribute (supports both seeded and custom attributes via name tokens)
    ATTRIBUTE_KEYWORDS = {
        "food quality": ["food", "meal", "dish", "fresh", "stale", "quality", "cook", "cold"],
        "taste": ["taste", "tasty", "delicious", "flavor", "bland", "spicy", "yummy", "salty"],
        "portion size": ["portion", "quantity", "serving", "small", "generous", "huge"],
        "staff behaviour": ["staff", "waiter", "waitress", "server", "reception", "nurse", "advisor", "rude", "friendly", "polite", "helpful", "courteous"],
        "hospitality": ["hospitality", "welcome", "welcoming", "warm", "guest"],
        "ambience": ["ambience", "ambiance", "atmosphere", "decor", "music", "noisy", "cozy", "seating"],
        "cleanliness": ["clean", "cleanliness", "dirty", "unclean", "hygiene", "hygienic", "filthy", "spotless", "messy"],
        "store cleanliness": ["clean", "cleanliness", "dirty", "aisle", "trial room", "hygiene"],
        "pricing": ["price", "pricing", "expensive", "overpriced", "cheap", "affordable", "cost", "value"],
        "repair cost": ["cost", "price", "expensive", "overcharged", "estimate", "bill", "invoice"],
        "billing": ["bill", "billing", "invoice", "insurance", "overcharged", "charge"],
        "billing speed": ["billing", "checkout", "queue", "counter", "cashier", "pos"],
        "delivery": ["delivery", "delivered", "packaging", "late", "on time"],
        "delivery punctuality": ["delivery", "punctual", "on time", "delayed", "late", "promised"],
        "waiting time": ["wait", "waiting", "delay", "delayed", "slow", "quick", "fast", "hour", "minutes"],
        "doctor expertise": ["doctor", "physician", "diagnosis", "explained", "knowledgeable", "surgeon"],
        "treatment quality": ["treatment", "recovery", "procedure", "cured", "effective"],
        "patient care": ["care", "caring", "empathy", "follow-up", "attentive"],
        "facilities": ["facility", "facilities", "equipment", "room", "parking", "ac", "bed"],
        "appointment management": ["appointment", "slot", "booking", "schedule", "rescheduled"],
        "product quality": ["product", "quality", "durable", "defective", "broken", "authentic"],
        "product availability": ["stock", "available", "availability", "out of stock", "variety", "sizes"],
        "staff assistance": ["associate", "staff", "assisted", "helpful", "ignored"],
        "offers": ["offer", "offers", "discount", "sale", "deal", "promo"],
        "customer service": ["customer service", "support", "helpdesk", "refund", "exchange"],
        "return policy": ["return", "exchange", "refund", "policy"],
        "transaction speed": ["transaction", "fast", "slow", "counter", "teller"],
        "loan processing": ["loan", "approval", "disbursement", "paperwork", "documentation"],
        "customer support": ["support", "helpline", "call center", "response", "responsive"],
        "transparency": ["transparent", "transparency", "hidden", "clear", "terms"],
        "charges": ["charge", "charges", "fee", "fees", "penalty", "hidden"],
        "digital banking": ["app", "mobile banking", "net banking", "online", "login", "crash"],
        "issue resolution": ["resolved", "resolution", "complaint", "ticket", "fixed", "unresolved"],
        "service quality": ["service", "servicing", "maintenance", "workmanship"],
        "technician expertise": ["technician", "mechanic", "diagnostic", "skill"],
        "spare parts availability": ["spare", "parts", "backorder", "component"],
        "vehicle condition": ["vehicle", "car", "bike", "scratches", "washed", "smooth"],
    }

    POSITIVE_WORDS = {
        "great", "good", "excellent", "amazing", "friendly", "helpful", "clean", "spotless",
        "fast", "quick", "fresh", "delicious", "tasty", "polite", "courteous", "affordable",
        "transparent", "smooth", "resolved", "punctual", "thorough", "attentive", "love", "loved",
        "wonderful", "professional", "generous", "cozy", "awesome", "best",
    }
    NEGATIVE_WORDS = {
        "bad", "poor", "terrible", "awful", "rude", "dirty", "unclean", "filthy", "slow",
        "delayed", "late", "expensive", "overpriced", "overcharged", "hidden", "rushed",
        "broken", "defective", "stale", "cold", "bland", "unresolved", "ignored", "worst",
        "disappointing", "disappointed", "long wait", "waiting", "unhelpful", "crash", "messy",
    }
    SARCASM_MARKERS = {"yeah right", "great job", "thanks for nothing", "oh wonderful", "what a joke"}

    def _classify_clause(self, clause: str) -> tuple[str, list[str], list[str]]:
        lower = clause.lower()
        tokens = set(re.findall(r"[a-z]+", lower))
        pos_hits = [w for w in self.POSITIVE_WORDS if w in tokens or (" " in w and w in lower)]
        neg_hits = [w for w in self.NEGATIVE_WORDS if w in tokens or (" " in w and w in lower)]

        if any(marker in lower for marker in self.SARCASM_MARKERS):
            return "Negative", [], ["Sarcastic dissatisfaction"]

        if pos_hits and neg_hits:
            return "Mixed", pos_hits, neg_hits
        if pos_hits:
            return "Positive", pos_hits, []
        if neg_hits:
            return "Negative", [], neg_hits
        return "Neutral", [], []

    def analyze(
        self,
        review: Review,
        configured_attributes: Sequence[AttributeDefinition],
    ) -> ReviewAnalysisResult:
        text = review.review_text.strip()
        lower_text = text.lower()
        clauses = [c.strip() for c in re.split(r"[.!?;]+|\bbut\b|\bhowever\b|\balthough\b", text, flags=re.IGNORECASE) if c.strip()]
        if not clauses:
            clauses = [text]

        detected_attributes: list[AttributeAnalysisItem] = []
        seen_attr_names: set[str] = set()

        for attr in configured_attributes:
            attr_key = attr.attribute_name.lower()
            keywords = self.ATTRIBUTE_KEYWORDS.get(
                attr_key,
                [tok for tok in re.findall(r"[a-z]+", attr_key) if len(tok) > 2],
            )
            matched_clauses = [
                c for c in clauses
                if any(re.search(rf"\b{re.escape(kw)}\b", c.lower()) for kw in keywords)
            ]
            if not matched_clauses:
                continue

            combined_evidence = "; ".join(matched_clauses[:2])
            pos_count = 0
            neg_count = 0
            for mc in matched_clauses:
                sent, _, _ = self._classify_clause(mc)
                if sent == "Positive":
                    pos_count += 1
                elif sent == "Negative":
                    neg_count += 1
                elif sent == "Mixed":
                    pos_count += 1
                    neg_count += 1

            if pos_count > 0 and neg_count > 0:
                attr_sentiment = "Mixed"
            elif pos_count > 0:
                attr_sentiment = "Positive"
            elif neg_count > 0:
                attr_sentiment = "Negative"
            else:
                attr_sentiment = "Neutral"

            if attr.attribute_name in seen_attr_names:
                continue
            seen_attr_names.add(attr.attribute_name)

            improvement = (
                f"Review and improve {attr.attribute_name.lower()} processes based on customer feedback."
                if attr_sentiment in ("Negative", "Mixed")
                else None
            )
            detected_attributes.append(
                AttributeAnalysisItem(
                    attribute_name=attr.attribute_name,
                    parent_attribute=attr.parent_attribute.attribute_name if attr.parent_attribute else "",
                    attribute_category=attr.attribute_category or "General",
                    sentiment=attr_sentiment,
                    confidence=0.82 if attr_sentiment != "Neutral" else 0.70,
                    customer_feedback=f"[DEMO] Customer mentioned {attr.attribute_name.lower()}: \"{matched_clauses[0]}\".",
                    evidence_text=combined_evidence[:300],
                    importance="High" if attr_sentiment in ("Negative", "Mixed") else "Medium",
                    recommended_improvement_area=improvement,
                )
            )

        # Level 1 overall sentiment from full text context (not solely star rating)
        all_pos = 0
        all_neg = 0
        pos_aspects: list[str] = []
        neg_aspects: list[str] = []
        for c in clauses:
            sent, p_hits, n_hits = self._classify_clause(c)
            if sent == "Positive":
                all_pos += 1
                pos_aspects.append(c[:100])
            elif sent == "Negative":
                all_neg += 1
                neg_aspects.append(c[:100])
            elif sent == "Mixed":
                all_pos += 1
                all_neg += 1
                pos_aspects.append(c[:100])
                neg_aspects.append(c[:100])

        # Also incorporate attribute-level signals
        for da in detected_attributes:
            if da.sentiment == "Positive":
                all_pos += 1
            elif da.sentiment == "Negative":
                all_neg += 1
            elif da.sentiment == "Mixed":
                all_pos += 1
                all_neg += 1

        if all_pos > 0 and all_neg > 0:
            overall_sentiment = "Mixed"
            score = 0.55
        elif all_pos > 0:
            overall_sentiment = "Positive"
            score = 0.88
        elif all_neg > 0:
            overall_sentiment = "Negative"
            score = 0.20
        else:
            overall_sentiment = "Neutral"
            score = 0.50

        key_topics = [a.attribute_name for a in detected_attributes] or ["General Experience"]
        neg_attr_names = [a.attribute_name for a in detected_attributes if a.sentiment in ("Negative", "Mixed")]
        complaint_category = ", ".join(neg_attr_names) if neg_attr_names else "None"

        if overall_sentiment == "Mixed":
            intent = "Share positive feedback while highlighting specific concerns"
        elif overall_sentiment == "Negative":
            intent = "Report dissatisfaction and request improvement"
        elif overall_sentiment == "Positive":
            intent = "Appreciate the business experience"
        else:
            intent = "Provide general observational feedback"

        return ReviewAnalysisResult(
            overall_sentiment=overall_sentiment,
            overall_confidence=score,
            customer_experience=(
                f"[DEMO MODE] Overall {overall_sentiment.lower()} feedback across "
                f"{len(detected_attributes)} identified attribute(s) (star rating {review.star_rating}/5)."
            ),
            key_topics=key_topics,
            positive_aspects=pos_aspects[:5],
            negative_aspects=neg_aspects[:5],
            customer_intent=intent,
            complaint_category=complaint_category,
            ai_analysis=(
                f"[DEMO MODE - Heuristic Analysis] Evaluated review text for {review.business.business_name} "
                f"({review.business.business_category}). Detected {len(detected_attributes)} mentioned attribute(s)."
            ),
            attributes=detected_attributes,
        )


def get_ai_provider() -> BaseAIProvider:
    provider_name = getattr(settings, "AI_PROVIDER", "mock").lower().strip()
    timeout = getattr(settings, "AI_REQUEST_TIMEOUT", 45)
    if provider_name == "gemini":
        return GeminiProvider(
            api_key=getattr(settings, "GEMINI_API_KEY", ""),
            model_name=getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash"),
            timeout=timeout,
        )
    if provider_name == "openai":
        return OpenAIProvider(
            api_key=getattr(settings, "OPENAI_API_KEY", ""),
            model_name=getattr(settings, "OPENAI_MODEL", "gpt-4o-mini"),
            timeout=timeout,
        )
    if provider_name == "mock":
        return MockDemoProvider()
    raise InvalidAIResponseError(
        f"Unsupported AI_PROVIDER '{provider_name}'. Supported providers: gemini, openai, mock."
    )
