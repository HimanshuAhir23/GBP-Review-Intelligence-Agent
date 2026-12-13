from __future__ import annotations

import logging
from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.reviews.models import Review
from services.ai.exceptions import TransientAIError
from .models import ImportBatch

logger = logging.getLogger(__name__)


def _refresh_batch_counters(batch_id: int) -> None:
    """Recompute batch counters from its persisted reviews and validation errors."""
    with transaction.atomic():
        batch = ImportBatch.objects.select_for_update().get(pk=batch_id)
        reviews_qs = Review.objects.filter(import_batch_id=batch_id)
        completed_count = reviews_qs.filter(processing_status=Review.STATUS_COMPLETED).count()
        failed_ai_count = reviews_qs.filter(processing_status=Review.STATUS_FAILED).count()
        pending_or_processing = reviews_qs.filter(
            processing_status__in=[Review.STATUS_PENDING, Review.STATUS_PROCESSING]
        ).count()

        validation_error_count = len(
            [e for e in (batch.error_summary or []) if e.get("error_type") != "processing_error"]
        )

        batch.processed_records = completed_count + failed_ai_count
        batch.successful_records = completed_count
        batch.failed_records = validation_error_count + failed_ai_count

        if pending_or_processing == 0:
            if batch.failed_records > 0:
                batch.status = ImportBatch.STATUS_COMPLETED_WITH_ERRORS
            else:
                batch.status = ImportBatch.STATUS_COMPLETED
            batch.completed_at = timezone.now()
        else:
            batch.status = ImportBatch.STATUS_PROCESSING

        batch.save(
            update_fields=[
                "processed_records",
                "successful_records",
                "failed_records",
                "status",
                "completed_at",
            ]
        )


@shared_task(
    bind=True,
    autoretry_for=(TransientAIError,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=getattr(settings, "AI_MAX_RETRIES", 2),
)
def analyze_review_task(self, review_id: int) -> dict:
    """Analyze a single review via the AI pipeline with duplicate-processing protection."""
    from services.ai.pipeline import analyze_and_persist_review

    with transaction.atomic():
        review = Review.objects.select_for_update().select_related("business").get(pk=review_id)
        if review.processing_status == Review.STATUS_COMPLETED:
            return {"review_id": review.id, "status": "already_completed"}
        review.processing_status = Review.STATUS_PROCESSING
        review.processing_error = ""
        review.save(update_fields=["processing_status", "processing_error"])

    try:
        analyze_and_persist_review(review)
        if review.import_batch_id:
            _refresh_batch_counters(review.import_batch_id)
        return {"review_id": review.id, "status": "completed"}
    except TransientAIError as exc:
        logger.warning("Transient AI error for review %s: %s", review.external_review_id, exc)
        if self.request.retries >= self.max_retries:
            _mark_review_failed(review.id, f"AI provider error after retries: {exc}")
        raise
    except Exception as exc:
        logger.exception("Permanent processing error for review %s", review.external_review_id)
        _mark_review_failed(review.id, str(exc))
        return {"review_id": review.id, "status": "failed", "error": str(exc)}


def _mark_review_failed(review_id: int, error_message: str) -> None:
    review = Review.objects.get(pk=review_id)
    review.processing_status = Review.STATUS_FAILED
    review.processing_error = error_message[:1000]
    review.processing_date = timezone.now()
    review.save(update_fields=["processing_status", "processing_error", "processing_date"])

    if review.import_batch_id:
        with transaction.atomic():
            batch = ImportBatch.objects.select_for_update().get(pk=review.import_batch_id)
            errors = list(batch.error_summary or [])
            errors.append(
                {
                    "row_number": None,
                    "review_id": review.external_review_id,
                    "error": error_message[:500],
                    "error_type": "processing_error",
                }
            )
            batch.error_summary = errors
            batch.save(update_fields=["error_summary"])
        _refresh_batch_counters(review.import_batch_id)


@shared_task(bind=True)
def process_import_batch_task(self, batch_id: int) -> dict:
    """Process all pending reviews in an import batch."""
    batch = ImportBatch.objects.get(pk=batch_id)
    batch.status = ImportBatch.STATUS_PROCESSING
    batch.celery_task_id = self.request.id or ""
    batch.save(update_fields=["status", "celery_task_id"])

    review_ids = list(
        Review.objects.filter(
            import_batch_id=batch_id,
            processing_status__in=[
                Review.STATUS_PENDING,
                Review.STATUS_PROCESSING,
                Review.STATUS_FAILED,
            ],
        ).values_list("id", flat=True)
    )

    for rid in review_ids:
        analyze_review_task.apply(args=[rid]) if settings.CELERY_TASK_ALWAYS_EAGER else analyze_review_task.delay(rid)

    _refresh_batch_counters(batch_id)
    return {"batch_id": batch_id, "dispatched": len(review_ids)}
