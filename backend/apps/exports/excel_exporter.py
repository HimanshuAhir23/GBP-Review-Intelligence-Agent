from __future__ import annotations

import io
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from apps.reviews.models import Review, ReviewAttribute

REVIEW_SUMMARY_HEADERS = [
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
]

ATTRIBUTE_LEVEL_HEADERS = [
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
]

HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
WRAP_ALIGNMENT = Alignment(vertical="top", wrap_text=True)
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_excel_text(value: str | None) -> str:
    """Prevent Excel formula injection by escaping leading formula characters."""
    if not value:
        return ""
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return f"'{text}"
    return text


def _style_worksheet(ws, headers: list[str], date_col_idx: int | None = None) -> None:
    ws.freeze_panes = "A2"
    last_col = get_column_letter(len(headers))
    last_row = max(ws.max_row, 1)
    ws.auto_filter.ref = f"A1:{last_col}{last_row}"

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 26

    for col_idx, header in enumerate(headers, start=1):
        max_len = len(header)
        for row_idx in range(2, ws.max_row + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.alignment = WRAP_ALIGNMENT
            if date_col_idx and col_idx == date_col_idx and cell.value is not None:
                cell.number_format = "yyyy-mm-dd hh:mm:ss"
            val_len = len(str(cell.value or ""))
            if val_len > max_len:
                max_len = val_len
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 48)


def _iter_reviews_in_chunks(reviews_qs, chunk_size: int = 500):
    """Yield reviews in memory-bounded chunks with prefetched attributes."""
    ids = list(reviews_qs.values_list("id", flat=True))
    for start in range(0, len(ids), chunk_size):
        batch_ids = ids[start : start + chunk_size]
        chunk_map = {
            r.id: r
            for r in Review.objects.filter(id__in=batch_ids)
            .select_related("business")
            .prefetch_related("attributes")
        }
        for rid in batch_ids:
            if rid in chunk_map:
                yield chunk_map[rid]


def _populate_review_summary_sheet(ws, reviews_list: list[Review]) -> None:
    ws.append(REVIEW_SUMMARY_HEADERS)
    for r in reviews_list:
        proc_dt = r.processing_date.replace(tzinfo=None) if r.processing_date else None
        score = round(float(r.overall_sentiment_score), 4) if r.overall_sentiment_score is not None else None
        ws.append(
            [
                sanitize_excel_text(r.external_review_id),
                sanitize_excel_text(r.business.business_name),
                sanitize_excel_text(r.business.business_category),
                sanitize_excel_text(r.overall_sentiment),
                score,
                sanitize_excel_text(r.customer_experience),
                sanitize_excel_text(", ".join(r.key_topics or [])),
                sanitize_excel_text(", ".join(r.positive_aspects or [])),
                sanitize_excel_text(", ".join(r.negative_aspects or [])),
                sanitize_excel_text(r.customer_intent),
                sanitize_excel_text(r.complaint_category),
                sanitize_excel_text(r.ai_analysis),
                proc_dt,
            ]
        )
    _style_worksheet(ws, REVIEW_SUMMARY_HEADERS, date_col_idx=13)


def _populate_attribute_sheet(ws, attributes: list[ReviewAttribute]) -> None:
    ws.append(ATTRIBUTE_LEVEL_HEADERS)
    for attr in attributes:
        conf = round(float(attr.sentiment_confidence), 4) if attr.sentiment_confidence is not None else None
        ws.append(
            [
                sanitize_excel_text(attr.review.external_review_id),
                sanitize_excel_text(attr.attribute_name),
                sanitize_excel_text(attr.sentiment),
                sanitize_excel_text(attr.customer_feedback),
                attr.attribute_definition_id if attr.attribute_definition_id is not None else "",
                sanitize_excel_text(attr.parent_attribute),
                sanitize_excel_text(attr.attribute_category),
                conf,
                sanitize_excel_text(attr.evidence_text),
                sanitize_excel_text(attr.attribute_importance),
                sanitize_excel_text(attr.recommended_improvement_area),
            ]
        )
    _style_worksheet(ws, ATTRIBUTE_LEVEL_HEADERS)


def build_export_workbook_bytes(
    reviews_qs,
    include_reviews: bool = True,
    include_attributes: bool = True,
) -> bytes:
    """Generate an Excel workbook with Review Summary and/or Attribute-Level Sentiment sheets."""
    wb = Workbook()
    reviews = list(_iter_reviews_in_chunks(reviews_qs))

    first_sheet_used = False
    if include_reviews:
        ws_reviews = wb.active
        ws_reviews.title = "Review Summary"
        _populate_review_summary_sheet(ws_reviews, reviews)
        first_sheet_used = True

    if include_attributes:
        ws_attrs = wb.create_sheet(title="Attribute-Level Sentiment") if first_sheet_used else wb.active
        ws_attrs.title = "Attribute-Level Sentiment"
        all_attrs = [attr for rev in reviews for attr in rev.attributes.all()]
        _populate_attribute_sheet(ws_attrs, all_attrs)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()
