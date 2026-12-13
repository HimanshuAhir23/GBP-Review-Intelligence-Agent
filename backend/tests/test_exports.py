import datetime
import io
from openpyxl import load_workbook
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from apps.attributes.seed_data import seed_default_attributes
from apps.businesses.models import Business
from apps.reviews.models import Review, ReviewAttribute
from services.ai.pipeline import analyze_and_persist_review
from services.ai.providers import MockDemoProvider


class ExcelExportTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        seed_default_attributes()
        self.restaurant = Business.objects.create(
            business_name="Grand Bistro", business_category="Restaurant / Hotel"
        )
        self.hospital = Business.objects.create(
            business_name="City Hospital", business_category="Hospital / Healthcare"
        )

    def _create_sample_analyzed_reviews(self):
        r1 = Review.objects.create(
            external_review_id="EXP-001",
            business=self.restaurant,
            review_text="The food was delicious and staff were friendly, but waiting time was slow and prices were expensive.",
            star_rating=4,
            review_date=datetime.date(2026, 11, 1),
        )
        analyze_and_persist_review(r1, provider=MockDemoProvider())

        r2 = Review.objects.create(
            external_review_id="EXP-002",
            business=self.hospital,
            review_text="Visited on Monday.",
            star_rating=3,
            review_date=datetime.date(2026, 11, 10),
        )
        analyze_and_persist_review(r2, provider=MockDemoProvider())
        return r1, r2

    # 1-7, 18-22, 25, 27-29
    def test_full_workbook_structure_formatting_types_and_db_match(self):
        r1, r2 = self._create_sample_analyzed_reviews()
        r1_attr_count = r1.attributes.count()
        self.assertGreaterEqual(r1_attr_count, 4)
        self.assertEqual(r2.attributes.count(), 0)  # 7: no artificial rows

        resp = self.client.get("/api/exports/full/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            resp["Content-Type"],
        )

        wb = load_workbook(io.BytesIO(resp.content))
        # 1. Exactly two sheets
        self.assertEqual(wb.sheetnames, ["Review Summary", "Attribute-Level Sentiment"])

        ws_rev = wb["Review Summary"]
        # 2 & 4. Exactly 13 columns in exact order
        rev_headers = [ws_rev.cell(row=1, column=i).value for i in range(1, 14)]
        self.assertEqual(ws_rev.max_column, 13)
        self.assertEqual(
            rev_headers,
            [
                "Review ID",
                "Business Name",
                "Business Category",
                "Overall Sentiment",
                "Overall Sentiment Score",
                "Customer Experience",
                "Key Topics",
                "Positive Aspects",
                "Negative Aspects",
                "Customer Intent",
                "Complaint Category",
                "AI Analysis",
                "Processing Date",
            ],
        )
        # 5. One review -> one summary row (2 reviews + 1 header = 3)
        self.assertEqual(ws_rev.max_row, 3)

        # 18-22. Formatting checks
        self.assertTrue(ws_rev.cell(row=1, column=1).font.bold)
        self.assertEqual(ws_rev.freeze_panes, "A2")
        self.assertEqual(ws_rev.auto_filter.ref, "A1:M3")
        self.assertTrue(ws_rev.cell(row=2, column=6).alignment.wrap_text)
        self.assertGreaterEqual(ws_rev.column_dimensions["A"].width, 14)

        # 25 & 29. Data types & DB match
        score_cell = ws_rev.cell(row=2, column=5).value
        date_cell = ws_rev.cell(row=2, column=13).value
        self.assertIsInstance(score_cell, float)
        self.assertIsInstance(date_cell, datetime.datetime)

        ws_attr = wb["Attribute-Level Sentiment"]
        # 3 & 4. Exactly 11 columns in exact order
        self.assertEqual(ws_attr.max_column, 11)
        attr_headers = [ws_attr.cell(row=1, column=i).value for i in range(1, 12)]
        self.assertEqual(
            attr_headers,
            [
                "Review ID",
                "Attribute",
                "Sentiment",
                "Customer Feedback",
                "Attribute ID",
                "Parent Attribute",
                "Attribute Category",
                "Sentiment Confidence",
                "Evidence / Review Text",
                "Attribute Importance",
                "Recommended Improvement Area",
            ],
        )
        # 6 & 7. Multiple attributes -> multiple rows; review with 0 attributes -> 0 rows
        self.assertEqual(ws_attr.max_row, 1 + r1_attr_count)
        self.assertEqual(ws_attr.freeze_panes, "A2")
        self.assertEqual(ws_attr.auto_filter.ref, f"A1:K{1 + r1_attr_count}")
        self.assertIsInstance(ws_attr.cell(row=2, column=8).value, float)

    # 8-12. Filtering tests
    def test_filtering_by_business_category_sentiment_dates_and_combined(self):
        self._create_sample_analyzed_reviews()

        # 8. Business ID
        resp_biz = self.client.get(f"/api/exports/full/?business_id={self.restaurant.id}")
        wb_biz = load_workbook(io.BytesIO(resp_biz.content))
        self.assertEqual(wb_biz["Review Summary"].max_row, 2)
        self.assertEqual(wb_biz["Review Summary"].cell(row=2, column=1).value, "EXP-001")

        # 9. Business Category
        resp_cat = self.client.get("/api/exports/full/?business_category=Hospital%20%2F%20Healthcare")
        wb_cat = load_workbook(io.BytesIO(resp_cat.content))
        self.assertEqual(wb_cat["Review Summary"].max_row, 2)
        self.assertEqual(wb_cat["Review Summary"].cell(row=2, column=1).value, "EXP-002")

        # 10. Overall Sentiment
        resp_sent = self.client.get("/api/exports/full/?overall_sentiment=Neutral")
        wb_sent = load_workbook(io.BytesIO(resp_sent.content))
        self.assertEqual(wb_sent["Review Summary"].max_row, 2)
        self.assertEqual(wb_sent["Review Summary"].cell(row=2, column=1).value, "EXP-002")

        # 11. Date range
        resp_date = self.client.get("/api/exports/full/?date_from=2026-11-05&date_to=2026-11-15")
        wb_date = load_workbook(io.BytesIO(resp_date.content))
        self.assertEqual(wb_date["Review Summary"].max_row, 2)
        self.assertEqual(wb_date["Review Summary"].cell(row=2, column=1).value, "EXP-002")

        # 12 & 17. Combined filters & empty filter results
        resp_empty_filter = self.client.get(
            f"/api/exports/full/?business_id={self.restaurant.id}&overall_sentiment=Neutral"
        )
        self.assertEqual(resp_empty_filter.status_code, 200)
        wb_ef = load_workbook(io.BytesIO(resp_empty_filter.content))
        self.assertEqual(wb_ef["Review Summary"].max_row, 1)

    # 13-15. Invalid filter parameters
    def test_invalid_business_id_and_dates_rejected(self):
        self.assertEqual(self.client.get("/api/exports/full/?business_id=abc").status_code, 400)
        self.assertEqual(self.client.get("/api/exports/full/?business_id=999999").status_code, 404)
        self.assertEqual(self.client.get("/api/exports/full/?date_from=bad-date").status_code, 400)
        self.assertEqual(self.client.get("/api/exports/full/?date_to=11-01-2026").status_code, 400)
        self.assertEqual(
            self.client.get("/api/exports/full/?date_from=2026-11-10&date_to=2026-11-01").status_code,
            400,
        )

    # 16. Empty dataset & separate endpoints
    def test_empty_dataset_and_separate_sheets(self):
        resp_empty = self.client.get("/api/exports/full/")
        self.assertEqual(resp_empty.status_code, 200)
        wb_empty = load_workbook(io.BytesIO(resp_empty.content))
        self.assertEqual(wb_empty.sheetnames, ["Review Summary", "Attribute-Level Sentiment"])
        self.assertEqual(wb_empty["Review Summary"].max_row, 1)

        resp_rev = self.client.get("/api/exports/reviews/")
        self.assertEqual(load_workbook(io.BytesIO(resp_rev.content)).sheetnames, ["Review Summary"])

        resp_attr = self.client.get("/api/exports/attributes/")
        self.assertEqual(
            load_workbook(io.BytesIO(resp_attr.content)).sheetnames, ["Attribute-Level Sentiment"]
        )

    # 23 & 24. Unicode preservation & Excel formula injection prevention
    def test_unicode_preserved_and_formula_injection_prevented(self):
        r = Review.objects.create(
            external_review_id="=CMD|'/C calc'!A0",
            business=self.restaurant,
            review_text="Café crème was great! 😊",
            star_rating=5,
            overall_sentiment="Positive",
            overall_sentiment_score=0.9,
            customer_experience="+HYPERLINK(\"http://evil.com\",\"Click\") — Café crème 😊",
            processing_status=Review.STATUS_COMPLETED,
            processing_date=timezone.now(),
        )
        ReviewAttribute.objects.create(
            review=r,
            attribute_name="Taste",
            sentiment="Positive",
            sentiment_confidence=0.95,
            customer_feedback="@SUM(1+1) Café crème",
            evidence_text="-1+1 Café",
            attribute_importance="High",
        )

        resp = self.client.get("/api/exports/full/")
        wb = load_workbook(io.BytesIO(resp.content))
        ws_rev = wb["Review Summary"]
        ws_attr = wb["Attribute-Level Sentiment"]

        self.assertTrue(str(ws_rev.cell(row=2, column=1).value).startswith("'="))
        self.assertTrue(str(ws_rev.cell(row=2, column=6).value).startswith("'+"))
        self.assertIn("Café crème 😊", str(ws_rev.cell(row=2, column=6).value))
        self.assertTrue(str(ws_attr.cell(row=2, column=4).value).startswith("'@"))
        self.assertTrue(str(ws_attr.cell(row=2, column=9).value).startswith("'-"))

    # 26. Large export chunking test (600 reviews)
    def test_large_export_600_reviews(self):
        reviews = [
            Review(
                external_review_id=f"BULK-{i:04d}",
                business=self.restaurant,
                review_text="Good food.",
                star_rating=5,
                overall_sentiment="Positive",
                overall_sentiment_score=0.88,
                customer_experience="Positive experience",
                processing_status=Review.STATUS_COMPLETED,
                processing_date=timezone.now(),
            )
            for i in range(600)
        ]
        Review.objects.bulk_create(reviews)

        resp = self.client.get("/api/exports/full/")
        self.assertEqual(resp.status_code, 200)
        wb = load_workbook(io.BytesIO(resp.content))
        self.assertEqual(wb["Review Summary"].max_row, 601)
