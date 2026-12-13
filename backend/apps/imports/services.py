from __future__ import annotations

import logging
from django.db import transaction
from django.utils import timezone
from apps.businesses.models import Business
from apps.reviews.models import Review
from .excel_parser import ExcelParseResult, parse_excel_file
from .models import ImportBatch

logger = logging.getLogger(__name__)


def preview_excel_upload(uploaded_file) -> dict:
    """Parse and validate Excel upload without persisting to the database."""
    existing_ids = set(Review.objects.values_list("external_review_id", flat=True))
    parsed: ExcelParseResult = parse_excel_file(uploaded_file, existing_review_ids=existing_ids)

    preview_rows = [
        {
            "row_number": row.row_number,
            "review_id": row.review_id,
            "business_name": row.business_name,
            "brand_name": row.brand_name,
            "business_category": row.business_category,
            "review_text": row.review_text,
            "star_rating": row.star_rating,
            "reviewer_name": row.reviewer_name,
            "review_date": row.review_date.isoformat() if row.review_date else None,
        }
        for row in parsed.valid_rows[:50]
    ]

    return {
        "file_name": parsed.file_name,
        "total_rows": parsed.total_rows,
        "valid_count": len(parsed.valid_rows),
        "error_count": len(parsed.errors),
        "duplicate_count": parsed.duplicate_count,
        "preview_rows": preview_rows,
        "errors": [err.to_dict() for err in parsed.errors],
    }


def _resolve_business_for_row(row, business_cache: dict) -> tuple[Business | None, str | None]:
    """Resolve a Business using location when supplied, or unique name+category match."""
    biz_key = (
        row.business_name.lower(),
        row.business_category.lower(),
        row.location.lower(),
    )
    if biz_key in business_cache:
        return business_cache[biz_key], None

    if row.location:
        business = Business.objects.filter(
            business_name__iexact=row.business_name,
            business_category__iexact=row.business_category,
            location__iexact=row.location,
        ).first()
        if business is None:
            business = Business.objects.create(
                business_name=row.business_name,
                business_category=row.business_category,
                location=row.location,
                brand_name=row.brand_name,
            )
        elif row.brand_name and not business.brand_name:
            business.brand_name = row.brand_name
            business.save(update_fields=["brand_name"])
        business_cache[biz_key] = business
        return business, None

    candidates = Business.objects.filter(
        business_name__iexact=row.business_name,
        business_category__iexact=row.business_category,
    )
    count = candidates.count()
    if count > 1:
        return None, (
            f"Ambiguous business '{row.business_name}' ({row.business_category}): "
            f"{count} branches exist. Include a Location column to identify the branch."
        )
    if count == 1:
        business = candidates.first()
        if row.brand_name and not business.brand_name:
            business.brand_name = row.brand_name
            business.save(update_fields=["brand_name"])
        business_cache[biz_key] = business
        return business, None

    business = Business.objects.create(
        business_name=row.business_name,
        business_category=row.business_category,
        location="",
        brand_name=row.brand_name,
    )
    business_cache[biz_key] = business
    return business, None


def create_import_batch_from_excel(uploaded_file) -> ImportBatch:
    """Validate Excel upload, create ImportBatch & pending Reviews, and return batch."""
    existing_ids = set(Review.objects.values_list("external_review_id", flat=True))
    parsed: ExcelParseResult = parse_excel_file(uploaded_file, existing_review_ids=existing_ids)

    validation_errors = [err.to_dict() for err in parsed.errors]

    with transaction.atomic():
        business_cache: dict[tuple[str, str, str], Business] = {}
        reviews_to_create: list[Review] = []
        pending_batch_reviews: list[tuple] = []

        for row in parsed.valid_rows:
            business, err_msg = _resolve_business_for_row(row, business_cache)
            if err_msg:
                validation_errors.append(
                    {
                        "row_number": row.row_number,
                        "review_id": row.review_id,
                        "error": err_msg,
                        "error_type": "ambiguous_business",
                    }
                )
                continue
            pending_batch_reviews.append((row, business))

        total_failed = len(validation_errors)

        if len(pending_batch_reviews) == 0:
            batch = ImportBatch.objects.create(
                file_name=parsed.file_name,
                total_records=parsed.total_rows,
                processed_records=0,
                successful_records=0,
                failed_records=total_failed,
                skipped_duplicates=parsed.duplicate_count,
                status=ImportBatch.STATUS_COMPLETED_WITH_ERRORS
                if total_failed > 0
                else ImportBatch.STATUS_FAILED,
                error_summary=validation_errors,
                completed_at=timezone.now(),
            )
            return batch

        batch = ImportBatch.objects.create(
            file_name=parsed.file_name,
            total_records=parsed.total_rows,
            processed_records=0,
            successful_records=0,
            failed_records=total_failed,
            skipped_duplicates=parsed.duplicate_count,
            status=ImportBatch.STATUS_PENDING,
            error_summary=validation_errors,
        )

        for row, business in pending_batch_reviews:
            reviews_to_create.append(
                Review(
                    external_review_id=row.review_id,
                    business=business,
                    import_batch=batch,
                    reviewer_name=row.reviewer_name,
                    review_text=row.review_text,
                    star_rating=row.star_rating,
                    review_date=row.review_date,
                    raw_source_data=row.raw_source_data,
                    processing_status=Review.STATUS_PENDING,
                )
            )

        Review.objects.bulk_create(reviews_to_create, batch_size=200)

    return batch
