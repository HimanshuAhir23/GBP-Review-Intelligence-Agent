import io
import os
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from openpyxl import load_workbook
from rest_framework.test import APIClient
from apps.attributes.seed_data import seed_default_attributes
from apps.reviews.models import Review


@override_settings(CELERY_TASK_ALWAYS_EAGER=True, AI_PROVIDER="mock")
class EndToEndWorkflowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        seed_default_attributes()

    def test_sample_reviews_excel_full_pipeline_to_export(self):
        sample_path = os.path.join(settings.PROJECT_ROOT, "sample_reviews.xlsx")
        self.assertTrue(os.path.exists(sample_path), "sample_reviews.xlsx must exist at project root")

        with open(sample_path, "rb") as f:
            upload = SimpleUploadedFile(
                "sample_reviews.xlsx",
                f.read(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        # 1. Import & eager AI analysis
        import_resp = self.client.post("/api/reviews/import/", {"file": upload}, format="multipart")
        self.assertEqual(import_resp.status_code, 202)
        batch_data = import_resp.json()
        self.assertEqual(batch_data["total_records"], 10)
        self.assertEqual(batch_data["successful_records"], 10)
        self.assertEqual(batch_data["status"], "completed")

        # 2. Verify Reviews & Detail API
        list_resp = self.client.get("/api/reviews/")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(list_resp.json()["count"], 10)

        first_id = Review.objects.get(external_review_id="GBP-1001").id
        detail_resp = self.client.get(f"/api/reviews/{first_id}/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertGreaterEqual(len(detail_resp.json()["attributes"]), 2)

        # 3. Verify Intelligence Summary & Attributes
        summary_resp = self.client.get("/api/intelligence/summary/")
        self.assertEqual(summary_resp.status_code, 200)
        self.assertEqual(summary_resp.json()["total_reviews_analyzed"], 10)
        self.assertEqual(summary_resp.json()["total_businesses"], 5)

        attr_resp = self.client.get("/api/intelligence/attributes/")
        self.assertEqual(attr_resp.status_code, 200)
        self.assertGreaterEqual(len(attr_resp.json()["attributes"]), 5)

        # 4. Verify Two-Sheet Export
        export_resp = self.client.get("/api/exports/full/")
        self.assertEqual(export_resp.status_code, 200)
        wb = load_workbook(io.BytesIO(export_resp.content))
        self.assertEqual(wb.sheetnames, ["Review Summary", "Attribute-Level Sentiment"])
        self.assertEqual(wb["Review Summary"].max_row, 11)
        self.assertGreater(wb["Attribute-Level Sentiment"].max_row, 11)
