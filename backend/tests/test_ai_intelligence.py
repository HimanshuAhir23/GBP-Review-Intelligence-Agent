import json
from datetime import date
from unittest.mock import MagicMock, patch
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from apps.attributes.models import AttributeDefinition
from apps.attributes.seed_data import seed_default_attributes
from apps.businesses.models import Business
from apps.imports.tasks import analyze_review_task
from apps.reviews.models import Review, ReviewAttribute
from services.ai.exceptions import InvalidAIResponseError, TransientAIError
from services.ai.pipeline import analyze_and_persist_review
from services.ai.providers import (
    BaseAIProvider,
    GeminiProvider,
    MockDemoProvider,
    OpenAIProvider,
    _parse_and_validate_json,
    get_ai_provider,
)
from services.ai.schemas import AttributeAnalysisItem, ReviewAnalysisResult

VALID_AI_JSON = json.dumps(
    {
        "overall_sentiment": "Mixed",
        "overall_confidence": 0.94,
        "customer_experience": "Friendly staff but unclean waiting area.",
        "key_topics": ["Staff Behaviour", "Cleanliness"],
        "positive_aspects": ["Friendly staff"],
        "negative_aspects": ["Unclean waiting area"],
        "customer_intent": "Provide mixed feedback",
        "complaint_category": "Cleanliness",
        "ai_analysis": "Customer praised staff and flagged cleanliness.",
        "attributes": [
            {
                "attribute_name": "Staff Behaviour",
                "parent_attribute": "",
                "attribute_category": "Service",
                "sentiment": "Positive",
                "confidence": 0.96,
                "customer_feedback": "Staff were friendly.",
                "evidence_text": "staff were friendly",
                "importance": "High",
                "recommended_improvement_area": None,
            },
            {
                "attribute_name": "Cleanliness",
                "parent_attribute": "",
                "attribute_category": "Hygiene",
                "sentiment": "Negative",
                "confidence": 0.91,
                "customer_feedback": "Waiting area was unclean.",
                "evidence_text": "unclean waiting area",
                "importance": "High",
                "recommended_improvement_area": "Increase cleaning frequency in waiting area",
            },
        ],
    }
)


class FlakyJSONProvider(BaseAIProvider):
    provider_name = "test-flaky"
    is_mock = False

    def __init__(self):
        self.calls = 0

    def analyze(self, review, configured_attributes):
        self.calls += 1
        if self.calls == 1:
            raise InvalidAIResponseError("Malformed JSON on first attempt")
        return _parse_and_validate_json(VALID_AI_JSON)


class AlwaysTransientFailProvider(BaseAIProvider):
    provider_name = "test-transient"
    is_mock = False

    def analyze(self, review, configured_attributes):
        raise TransientAIError("429 Rate limit exceeded")


class AlwaysPermanentFailProvider(BaseAIProvider):
    provider_name = "test-permanent"
    is_mock = False

    def analyze(self, review, configured_attributes):
        raise InvalidAIResponseError("Unrecoverable malformed JSON")


class AIIntelligenceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        seed_default_attributes()
        self.restaurant = Business.objects.create(
            business_name="Spice Garden", business_category="Restaurant / Hotel"
        )
        self.hospital = Business.objects.create(
            business_name="Apex Hospital", business_category="Hospital / Healthcare"
        )

    # 1. Valid Gemini API response
    def test_01_valid_gemini_api_response(self):
        review = Review.objects.create(
            external_review_id="P4-01",
            business=self.restaurant,
            review_text="Staff were friendly but unclean waiting area.",
            star_rating=4,
        )
        mock_response = MagicMock()
        mock_response.text = VALID_AI_JSON
        with patch("google.genai.Client") as mock_client_cls:
            mock_client_cls.return_value.models.generate_content.return_value = mock_response
            provider = GeminiProvider(api_key="fake-gemini-key", model_name="gemini-2.5-flash")
            analyze_and_persist_review(review, provider=provider)

        review.refresh_from_db()
        self.assertEqual(review.analysis_provider, "gemini")
        self.assertFalse(review.is_mock_analysis)
        self.assertEqual(review.overall_sentiment, "Mixed")
        self.assertEqual(review.attributes.count(), 2)

    # 2. Valid OpenAI API response
    def test_02_valid_openai_api_response(self):
        review = Review.objects.create(
            external_review_id="P4-02",
            business=self.restaurant,
            review_text="Staff were friendly but unclean waiting area.",
            star_rating=4,
        )
        mock_completion = MagicMock()
        mock_completion.choices = [MagicMock(message=MagicMock(content=VALID_AI_JSON))]
        with patch("openai.OpenAI") as mock_openai_cls:
            mock_openai_cls.return_value.chat.completions.create.return_value = mock_completion
            provider = OpenAIProvider(api_key="fake-openai-key", model_name="gpt-4o-mini")
            analyze_and_persist_review(review, provider=provider)

        review.refresh_from_db()
        self.assertEqual(review.analysis_provider, "openai")
        self.assertFalse(review.is_mock_analysis)
        self.assertEqual(review.overall_sentiment, "Mixed")

    # 3. Mock provider response
    def test_03_mock_provider_response(self):
        review = Review.objects.create(
            external_review_id="P4-03",
            business=self.restaurant,
            review_text="The food was delicious and staff were friendly.",
            star_rating=5,
        )
        analyze_and_persist_review(review, provider=MockDemoProvider())
        review.refresh_from_db()
        self.assertTrue(review.is_mock_analysis)
        self.assertEqual(review.analysis_provider, "mock-demo")
        self.assertIn("[DEMO MODE]", review.customer_experience)

    # 4. Invalid provider configuration
    @override_settings(AI_PROVIDER="unknown_llm")
    def test_04_invalid_provider_configuration(self):
        with self.assertRaises(InvalidAIResponseError):
            get_ai_provider()

    # 5. Missing API key
    @override_settings(AI_PROVIDER="gemini", GEMINI_API_KEY="")
    def test_05_missing_api_key_gemini(self):
        with self.assertRaises(InvalidAIResponseError):
            get_ai_provider()

    @override_settings(AI_PROVIDER="openai", OPENAI_API_KEY="")
    def test_05_missing_api_key_openai(self):
        with self.assertRaises(InvalidAIResponseError):
            get_ai_provider()

    # 6. Malformed JSON response
    def test_06_malformed_json_response(self):
        with self.assertRaises(InvalidAIResponseError):
            _parse_and_validate_json("{not valid json")

    # 7. Missing mandatory AI response fields
    def test_07_missing_mandatory_ai_response_fields(self):
        with self.assertRaises(InvalidAIResponseError):
            _parse_and_validate_json(json.dumps({"overall_sentiment": "Positive"}))

    # 8. Invalid sentiment values
    def test_08_invalid_sentiment_values(self):
        bad = json.loads(VALID_AI_JSON)
        bad["overall_sentiment"] = "SuperHappy"
        with self.assertRaises(InvalidAIResponseError):
            _parse_and_validate_json(json.dumps(bad))

    # 9. Confidence score outside 0-1
    def test_09_confidence_score_outside_range(self):
        bad = json.loads(VALID_AI_JSON)
        bad["overall_confidence"] = 1.45
        with self.assertRaises(InvalidAIResponseError):
            _parse_and_validate_json(json.dumps(bad))

        bad2 = json.loads(VALID_AI_JSON)
        bad2["attributes"][0]["confidence"] = -0.2
        with self.assertRaises(InvalidAIResponseError):
            _parse_and_validate_json(json.dumps(bad2))

    # 10. 5-star review with negative text
    def test_10_five_star_review_with_negative_text(self):
        review = Review.objects.create(
            external_review_id="P4-10",
            business=self.restaurant,
            review_text="The staff were rude, food was cold, and the dining area was filthy.",
            star_rating=5,
        )
        analyze_and_persist_review(review, provider=MockDemoProvider())
        review.refresh_from_db()
        self.assertEqual(review.overall_sentiment, "Negative")

    # 11. 1-star review with positive text
    def test_11_one_star_review_with_positive_text(self):
        review = Review.objects.create(
            external_review_id="P4-11",
            business=self.restaurant,
            review_text="Delicious food, spotless tables, and super friendly staff!",
            star_rating=1,
        )
        analyze_and_persist_review(review, provider=MockDemoProvider())
        review.refresh_from_db()
        self.assertEqual(review.overall_sentiment, "Positive")

    # 12, 13, 14. Mixed sentiment, multiple attributes, unmentioned attributes excluded
    def test_12_13_14_mixed_multiple_attributes_and_unmentioned_excluded(self):
        review = Review.objects.create(
            external_review_id="P4-12",
            business=self.restaurant,
            review_text="The food was delicious and staff were friendly, but the waiting area was dirty and prices were expensive.",
            star_rating=5,
        )
        analyze_and_persist_review(review, provider=MockDemoProvider())
        review.refresh_from_db()

        self.assertEqual(review.overall_sentiment, "Mixed")
        attrs = {a.attribute_name: a for a in review.attributes.all()}
        self.assertGreaterEqual(len(attrs), 3)
        self.assertEqual(attrs["Staff Behaviour"].sentiment, "Positive")
        self.assertEqual(attrs["Cleanliness"].sentiment, "Negative")
        self.assertEqual(attrs["Pricing"].sentiment, "Negative")
        self.assertNotIn("Delivery", attrs)
        self.assertNotIn("Portion Size", attrs)

    # 15 & 16. Custom attributes + parent-child attribute hierarchy
    def test_15_16_custom_attributes_and_parent_child_hierarchy(self):
        AttributeDefinition.objects.create(
            business_category="Hospital / Healthcare",
            attribute_name="Pharmacy",
            attribute_category="Facilities",
            description="In-house pharmacy speed.",
            business=self.hospital,
            is_system_defined=False,
            is_active=True,
        )
        review = Review.objects.create(
            external_review_id="P4-15",
            business=self.hospital,
            review_text="Doctor was knowledgeable and treatment was effective, however the pharmacy was slow.",
            star_rating=4,
        )
        analyze_and_persist_review(review, provider=MockDemoProvider())
        attrs = {a.attribute_name: a for a in review.attributes.all()}

        self.assertIn("Pharmacy", attrs)
        self.assertEqual(attrs["Pharmacy"].sentiment, "Negative")
        # Treatment Quality has parent Doctor Expertise in seeded hierarchy
        self.assertIn("Treatment Quality", attrs)
        self.assertEqual(attrs["Treatment Quality"].parent_attribute, "Doctor Expertise")

    # 17. Transient API failure and retry
    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_17_transient_api_failure_and_retry(self):
        review = Review.objects.create(
            external_review_id="P4-17",
            business=self.restaurant,
            review_text="Great food.",
            star_rating=5,
        )
        with patch("services.ai.pipeline.get_ai_provider", return_value=AlwaysTransientFailProvider()):
            analyze_review_task.apply(args=[review.id])

        review.refresh_from_db()
        self.assertEqual(review.processing_status, Review.STATUS_FAILED)
        self.assertIn("429 Rate limit exceeded", review.processing_error)

    # 18. Permanent AI failure handling (and malformed JSON retry exhaustion)
    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_18_permanent_ai_failure_handling(self):
        review = Review.objects.create(
            external_review_id="P4-18",
            business=self.restaurant,
            review_text="Great food.",
            star_rating=5,
        )
        with patch("services.ai.pipeline.get_ai_provider", return_value=AlwaysPermanentFailProvider()):
            res = analyze_review_task.apply(args=[review.id]).get()

        review.refresh_from_db()
        self.assertEqual(res["status"], "failed")
        self.assertEqual(review.processing_status, Review.STATUS_FAILED)
        self.assertIn("Unrecoverable malformed JSON", review.processing_error)

    # 19 & 21. Duplicate analysis prevention & concurrent analysis guard
    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, AI_PROVIDER="mock")
    def test_19_and_21_duplicate_and_concurrent_analysis_prevention(self):
        review = Review.objects.create(
            external_review_id="P4-19",
            business=self.restaurant,
            review_text="Great taste!",
            star_rating=5,
        )
        r1 = analyze_review_task.apply(args=[review.id]).get()
        r2 = analyze_review_task.apply(args=[review.id]).get()
        self.assertEqual(r1["status"], "completed")
        self.assertEqual(r2["status"], "already_completed")

    # 20. Database rollback on persistence failure
    def test_20_database_rollback_on_persistence_failure(self):
        review = Review.objects.create(
            external_review_id="P4-20",
            business=self.restaurant,
            review_text="Staff were friendly.",
            star_rating=5,
            processing_status=Review.STATUS_PENDING,
        )
        with patch(
            "services.ai.pipeline.ReviewAttribute.objects.bulk_create",
            side_effect=RuntimeError("Simulated DB write failure"),
        ):
            with self.assertRaises(RuntimeError):
                analyze_and_persist_review(review, provider=MockDemoProvider())

        review.refresh_from_db()
        self.assertEqual(review.processing_status, Review.STATUS_PENDING)
        self.assertEqual(review.overall_sentiment, "")
        self.assertEqual(ReviewAttribute.objects.filter(review=review).count(), 0)

    # 22, 23, 24. Trigger API with invalid review IDs, batch ID, business ID
    def test_22_23_24_trigger_api_invalid_ids(self):
        resp_rev_bad_type = self.client.post(
            "/api/intelligence/analyze/", {"review_ids": ["abc"]}, format="json"
        )
        self.assertEqual(resp_rev_bad_type.status_code, 400)

        resp_rev_missing = self.client.post(
            "/api/intelligence/analyze/", {"review_ids": [999999]}, format="json"
        )
        self.assertEqual(resp_rev_missing.status_code, 404)

        resp_batch_missing = self.client.post(
            "/api/intelligence/analyze/", {"batch_id": 999999}, format="json"
        )
        self.assertEqual(resp_batch_missing.status_code, 404)

        resp_biz_missing = self.client.post(
            "/api/intelligence/analyze/", {"business_id": 999999}, format="json"
        )
        self.assertEqual(resp_biz_missing.status_code, 404)

    # 25. Synchronous vs asynchronous processing
    @override_settings(CELERY_TASK_ALWAYS_EAGER=False, AI_PROVIDER="mock")
    def test_25_sync_vs_async_processing(self):
        r_sync = Review.objects.create(
            external_review_id="P4-25-SYNC",
            business=self.restaurant,
            review_text="Tasty food.",
            star_rating=5,
        )
        sync_resp = self.client.post(
            "/api/intelligence/analyze/", {"review_ids": [r_sync.id], "sync": True}, format="json"
        )
        self.assertEqual(sync_resp.status_code, 200)
        self.assertEqual(sync_resp.json()["processed"], 1)

        r_async = Review.objects.create(
            external_review_id="P4-25-ASYNC",
            business=self.restaurant,
            review_text="Tasty food.",
            star_rating=5,
        )
        with patch("apps.intelligence.views.analyze_review_task.delay") as mock_delay:
            async_resp = self.client.post(
                "/api/intelligence/analyze/", {"review_ids": [r_async.id], "sync": False}, format="json"
            )
            mock_delay.assert_called_once_with(r_async.id)
        self.assertEqual(async_resp.status_code, 202)
        self.assertEqual(async_resp.json()["queued"], 1)

    # 26, 27, 28, 29. Dashboard summary, attribute intelligence, trends, and business filtering
    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, AI_PROVIDER="mock")
    def test_26_27_28_29_analytics_accuracy_and_business_filtering(self):
        r1 = Review.objects.create(
            external_review_id="P4-26-1",
            business=self.restaurant,
            review_text="Great taste and friendly staff!",
            star_rating=5,
            review_date=date(2026, 11, 5),
        )
        r2 = Review.objects.create(
            external_review_id="P4-26-2",
            business=self.hospital,
            review_text="Waiting time was awful and dirty room.",
            star_rating=1,
            review_date=date(2026, 11, 6),
        )
        analyze_and_persist_review(r1, provider=MockDemoProvider())
        analyze_and_persist_review(r2, provider=MockDemoProvider())

        summary_all = self.client.get("/api/intelligence/summary/").json()
        self.assertEqual(summary_all["total_reviews_analyzed"], 2)
        self.assertEqual(summary_all["positive_reviews"], 1)
        self.assertEqual(summary_all["negative_reviews"], 1)

        summary_rest = self.client.get(
            f"/api/intelligence/summary/?business_id={self.restaurant.id}"
        ).json()
        self.assertEqual(summary_rest["total_reviews_analyzed"], 1)
        self.assertEqual(summary_rest["positive_reviews"], 1)
        self.assertEqual(summary_rest["negative_reviews"], 0)

        attr_rest = self.client.get(
            f"/api/intelligence/attributes/?business_id={self.restaurant.id}"
        ).json()
        attr_names = {a["attribute_name"] for a in attr_rest["attributes"]}
        self.assertIn("Staff Behaviour", attr_names)
        self.assertNotIn("Waiting Time", attr_names)

        trends = self.client.get("/api/intelligence/trends/").json()["trends"]
        self.assertEqual(len(trends), 2)
        self.assertEqual(trends[0]["date"], "2026-11-05")
        self.assertEqual(trends[0]["Positive"], 1)

    # 30. Analytics with zero analyzed reviews
    def test_30_analytics_with_zero_analyzed_reviews(self):
        summary = self.client.get("/api/intelligence/summary/").json()
        self.assertEqual(summary["total_reviews_analyzed"], 0)
        self.assertEqual(summary["positive_reviews"], 0)
        self.assertEqual(summary["most_appreciated_attributes"], [])

        attrs = self.client.get("/api/intelligence/attributes/").json()
        self.assertEqual(attrs["attributes"], [])

        trends = self.client.get("/api/intelligence/trends/").json()
        self.assertEqual(trends["trends"], [])
