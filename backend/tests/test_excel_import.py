import io
from unittest.mock import patch
import pandas as pd
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from apps.businesses.models import Business
from apps.imports.models import ImportBatch
from apps.imports.tasks import analyze_review_task, process_import_batch_task
from apps.reviews.models import Review


def _build_xlsx_file(rows: list[dict], filename: str = "reviews.xlsx") -> SimpleUploadedFile:
    df = pd.DataFrame(rows)
    buffer = io.BytesIO()
    df.to_excel(buffer, index=False, engine="openpyxl")
    buffer.seek(0)
    return SimpleUploadedFile(
        filename,
        buffer.read(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def _fake_analyze_and_persist(review: Review) -> None:
    review.overall_sentiment = Review.SENTIMENT_POSITIVE
    review.overall_sentiment_score = 0.92
    review.customer_experience = "Positive customer experience."
    review.processing_status = Review.STATUS_COMPLETED
    review.processing_date = timezone.now()
    review.save(
        update_fields=[
            "overall_sentiment",
            "overall_sentiment_score",
            "customer_experience",
            "processing_status",
            "processing_date",
        ]
    )


@override_settings(CELERY_TASK_ALWAYS_EAGER=False)
class ExcelImportTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_01_upload_valid_excel_file(self):
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-VALID-1",
                    "Business Name": "Bistro Verde",
                    "Brand Name": "Verde Hospitality",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Delicious pasta and attentive service.",
                    "Star Rating": 5,
                    "Reviewer Name": "Maya",
                    "Review Date": "2026-10-10",
                }
            ]
        )
        with patch("apps.imports.views.process_import_batch_task.delay") as mock_delay:
            mock_delay.return_value.id = "task-valid-1"
            resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")
            mock_delay.assert_called_once()

        self.assertEqual(resp.status_code, 202)
        data = resp.json()
        self.assertEqual(data["total_records"], 1)
        self.assertEqual(data["failed_records"], 0)
        self.assertEqual(Review.objects.filter(external_review_id="REV-VALID-1").count(), 1)

    def test_02_missing_mandatory_columns_rejected(self):
        bad_excel = _build_xlsx_file(
            [{"Review ID": "R1", "Business Name": "Cafe One"}],
            filename="missing_cols.xlsx",
        )
        resp = self.client.post("/api/reviews/import/", {"file": bad_excel}, format="multipart")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Missing mandatory columns", resp.json()["detail"])

    def test_03_mixed_valid_and_invalid_rows(self):
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-MIX-1",
                    "Business Name": "Cafe Alpha",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Great coffee and friendly staff!",
                    "Star Rating": 5,
                },
                {
                    "Review ID": "REV-MIX-2",
                    "Business Name": "Cafe Alpha",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "",
                    "Star Rating": 4,
                },
                {
                    "Review ID": "REV-MIX-3",
                    "Business Name": "Cafe Alpha",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Bad rating value",
                    "Star Rating": 9,
                },
            ]
        )
        with patch("apps.imports.views.process_import_batch_task.delay") as mock_delay:
            mock_delay.return_value.id = "task-mix-1"
            resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")

        self.assertEqual(resp.status_code, 202)
        data = resp.json()
        self.assertEqual(data["total_records"], 3)
        self.assertEqual(data["failed_records"], 2)
        self.assertEqual(len(data["error_summary"]), 2)
        self.assertTrue(Review.objects.filter(external_review_id="REV-MIX-1").exists())
        self.assertFalse(Review.objects.filter(external_review_id="REV-MIX-2").exists())

    def test_04_duplicate_review_ids_skipped(self):
        existing_biz = Business.objects.create(
            business_name="Cafe Alpha", business_category="Restaurant / Hotel"
        )
        Review.objects.create(
            external_review_id="REV-EXISTING",
            business=existing_biz,
            review_text="Existing review",
            star_rating=4,
        )
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-DUP-NEW",
                    "Business Name": "Cafe Alpha",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "First occurrence",
                    "Star Rating": 5,
                },
                {
                    "Review ID": "REV-DUP-NEW",
                    "Business Name": "Cafe Alpha",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Duplicate in file",
                    "Star Rating": 5,
                },
                {
                    "Review ID": "REV-EXISTING",
                    "Business Name": "Cafe Alpha",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Duplicate in DB",
                    "Star Rating": 3,
                },
            ]
        )
        with patch("apps.imports.views.process_import_batch_task.delay") as mock_delay:
            mock_delay.return_value.id = "task-dup-1"
            resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")

        self.assertEqual(resp.status_code, 202)
        data = resp.json()
        self.assertEqual(data["skipped_duplicates"], 2)
        self.assertEqual(Review.objects.filter(external_review_id="REV-DUP-NEW").count(), 1)

    def test_05_preview_endpoint_does_not_save_records(self):
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-PREV-1",
                    "Business Name": "City Clinic",
                    "Business Category": "Hospital / Healthcare",
                    "Review Text": "Doctor was very thorough.",
                    "Star Rating": 5,
                }
            ]
        )
        resp = self.client.post("/api/imports/preview/", {"file": excel}, format="multipart")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["valid_count"], 1)
        self.assertEqual(body["error_count"], 0)
        self.assertEqual(ImportBatch.objects.count(), 0)
        self.assertEqual(Review.objects.count(), 0)

    def test_06_upload_while_redis_unavailable(self):
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-NOREDIS-1",
                    "Business Name": "Metro Bank",
                    "Business Category": "Banking / Financial Services",
                    "Review Text": "Fast counter service.",
                    "Star Rating": 5,
                }
            ]
        )
        with patch(
            "apps.imports.views.process_import_batch_task.delay",
            side_effect=ConnectionError("Redis connection refused"),
        ):
            resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")

        self.assertEqual(resp.status_code, 202)
        data = resp.json()
        self.assertEqual(data["status"], ImportBatch.STATUS_PENDING)
        self.assertTrue(Review.objects.filter(external_review_id="REV-NOREDIS-1").exists())

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_07_and_08_celery_restart_resilience_and_batch_counters(self):
        biz = Business.objects.create(
            business_name="AutoCare Pro", business_category="Automobile / Service Center"
        )
        batch = ImportBatch.objects.create(
            file_name="restart_test.xlsx", total_records=2, status=ImportBatch.STATUS_PROCESSING
        )
        r1 = Review.objects.create(
            external_review_id="REV-RST-1",
            business=biz,
            import_batch=batch,
            review_text="Great repair.",
            star_rating=5,
            processing_status=Review.STATUS_COMPLETED,
        )
        r2 = Review.objects.create(
            external_review_id="REV-RST-2",
            business=biz,
            import_batch=batch,
            review_text="Delayed delivery.",
            star_rating=3,
            processing_status=Review.STATUS_PROCESSING,  # interrupted mid-flight before restart
        )

        with patch("services.ai.pipeline.analyze_and_persist_review", side_effect=_fake_analyze_and_persist) as mock_ai:
            process_import_batch_task.apply(args=[batch.id])
            # Only r2 should be analyzed; r1 was already completed
            mock_ai.assert_called_once_with(r2)

        batch.refresh_from_db()
        self.assertEqual(batch.status, ImportBatch.STATUS_COMPLETED)
        self.assertEqual(batch.processed_records, 2)
        self.assertEqual(batch.successful_records, 2)
        self.assertEqual(batch.failed_records, 0)
        self.assertIsNotNone(batch.completed_at)

        status_resp = self.client.get(f"/api/imports/{batch.id}/status/")
        self.assertEqual(status_resp.status_code, 200)
        self.assertEqual(status_resp.json()["progress_percent"], 100.0)

    def test_09_submit_same_import_request_twice(self):
        rows = [
            {
                "Review ID": "REV-IDEM-1",
                "Business Name": "ShopSmart",
                "Business Category": "Retail / Shopping",
                "Review Text": "Good discounts.",
                "Star Rating": 4,
            }
        ]
        with patch("apps.imports.views.process_import_batch_task.delay") as mock_delay:
            mock_delay.return_value.id = "task-idem"
            resp1 = self.client.post(
                "/api/reviews/import/", {"file": _build_xlsx_file(rows)}, format="multipart"
            )
            resp2 = self.client.post(
                "/api/reviews/import/", {"file": _build_xlsx_file(rows)}, format="multipart"
            )

        self.assertEqual(resp1.status_code, 202)
        self.assertEqual(resp2.status_code, 202)
        self.assertEqual(resp2.json()["skipped_duplicates"], 1)
        self.assertEqual(Review.objects.filter(external_review_id="REV-IDEM-1").count(), 1)

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_10_each_review_analyzed_only_once(self):
        biz = Business.objects.create(
            business_name="Cafe Once", business_category="Restaurant / Hotel"
        )
        review = Review.objects.create(
            external_review_id="REV-ONCE-1",
            business=biz,
            review_text="Nice ambience.",
            star_rating=5,
            processing_status=Review.STATUS_PENDING,
        )
        with patch("services.ai.pipeline.analyze_and_persist_review", side_effect=_fake_analyze_and_persist) as mock_ai:
            res1 = analyze_review_task.apply(args=[review.id]).get()
            res2 = analyze_review_task.apply(args=[review.id]).get()

        self.assertEqual(res1["status"], "completed")
        self.assertEqual(res2["status"], "already_completed")
        self.assertEqual(mock_ai.call_count, 1)

    def test_invalid_file_type_rejected(self):
        bad_file = SimpleUploadedFile("notes.txt", b"hello", content_type="text/plain")
        resp = self.client.post("/api/reviews/import/", {"file": bad_file}, format="multipart")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Unsupported file type", resp.json()["detail"])

    def test_import_matches_existing_business_with_location_no_duplicate(self):
        existing = Business.objects.create(
            business_name="Location Bistro",
            business_category="Restaurant / Hotel",
            location="Downtown",
        )
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-LOC-1",
                    "Business Name": "Location Bistro",
                    "Brand Name": "Bistro Group",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Great food!",
                    "Star Rating": 5,
                }
            ]
        )
        with patch("apps.imports.views.process_import_batch_task.delay") as mock_delay:
            mock_delay.return_value.id = "task-loc-1"
            resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")

        self.assertEqual(resp.status_code, 202)
        self.assertEqual(Business.objects.filter(business_name="Location Bistro").count(), 1)
        rev = Review.objects.get(external_review_id="REV-LOC-1")
        self.assertEqual(rev.business_id, existing.id)

    def test_ambiguous_multi_branch_rejected_when_location_missing(self):
        Business.objects.create(
            business_name="Multi Branch Cafe",
            business_category="Restaurant / Hotel",
            location="North",
        )
        Business.objects.create(
            business_name="Multi Branch Cafe",
            business_category="Restaurant / Hotel",
            location="South",
        )
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-AMB-1",
                    "Business Name": "Multi Branch Cafe",
                    "Business Category": "Restaurant / Hotel",
                    "Review Text": "Ambiguous branch review.",
                    "Star Rating": 5,
                }
            ]
        )
        resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")
        self.assertEqual(resp.status_code, 202)
        data = resp.json()
        self.assertEqual(data["failed_records"], 1)
        self.assertEqual(data["error_summary"][0]["error_type"], "ambiguous_business")
        self.assertFalse(Review.objects.filter(external_review_id="REV-AMB-1").exists())

    def test_distinct_branches_with_location_column_preserved(self):
        b_north = Business.objects.create(
            business_name="Branch Cafe",
            business_category="Restaurant / Hotel",
            location="North",
        )
        b_south = Business.objects.create(
            business_name="Branch Cafe",
            business_category="Restaurant / Hotel",
            location="South",
        )
        excel = _build_xlsx_file(
            [
                {
                    "Review ID": "REV-BR-N",
                    "Business Name": "Branch Cafe",
                    "Business Category": "Restaurant / Hotel",
                    "Location": "North",
                    "Review Text": "North branch great!",
                    "Star Rating": 5,
                },
                {
                    "Review ID": "REV-BR-S",
                    "Business Name": "Branch Cafe",
                    "Business Category": "Restaurant / Hotel",
                    "Location": "South",
                    "Review Text": "South branch great!",
                    "Star Rating": 4,
                },
            ]
        )
        with patch("apps.imports.views.process_import_batch_task.delay") as mock_delay:
            mock_delay.return_value.id = "task-br"
            resp = self.client.post("/api/reviews/import/", {"file": excel}, format="multipart")
        self.assertEqual(resp.status_code, 202)
        self.assertEqual(Review.objects.get(external_review_id="REV-BR-N").business_id, b_north.id)
        self.assertEqual(Review.objects.get(external_review_id="REV-BR-S").business_id, b_south.id)
