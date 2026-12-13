from __future__ import annotations

import datetime
import io
import os
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from django.conf import settings

ALLOWED_EXTENSIONS = {".xlsx", ".xls"}

# Canonical column names -> accepted normalized aliases
COLUMN_ALIASES = {
    "review_id": {"review id", "review_id", "external_review_id", "id"},
    "business_name": {"business name", "business_name", "store name", "store"},
    "brand_name": {"brand name", "brand_name", "brand"},
    "business_category": {"business category", "business_category", "category", "industry"},
    "review_text": {"review text", "review_text", "review", "comment", "feedback"},
    "star_rating": {"star rating", "star_rating", "rating", "stars"},
    "reviewer_name": {"reviewer name", "reviewer_name", "reviewer", "author", "customer name"},
    "review_date": {"review date", "review_date", "date"},
    "location": {"location", "branch", "address", "store location", "city"},
}

MANDATORY_COLUMNS = [
    "review_id",
    "business_name",
    "business_category",
    "review_text",
    "star_rating",
]


class ExcelValidationError(Exception):
    """Raised for file-level or header-level validation failures."""


@dataclass
class ParsedRow:
    row_number: int
    review_id: str
    business_name: str
    brand_name: str
    business_category: str
    review_text: str
    star_rating: int
    reviewer_name: str
    review_date: datetime.date | None
    raw_source_data: dict[str, Any]
    location: str = ""


@dataclass
class RowError:
    row_number: int
    review_id: str
    error: str
    error_type: str = "validation_error"  # validation_error | duplicate_error

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_number": self.row_number,
            "review_id": self.review_id,
            "error": self.error,
            "error_type": self.error_type,
        }


@dataclass
class ExcelParseResult:
    file_name: str
    total_rows: int
    valid_rows: list[ParsedRow] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    duplicate_count: int = 0


def validate_uploaded_file(uploaded_file) -> None:
    if not uploaded_file:
        raise ExcelValidationError("No file was provided.")

    file_name = getattr(uploaded_file, "name", "") or ""
    ext = os.path.splitext(file_name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ExcelValidationError(
            f"Unsupported file type '{ext or 'unknown'}'. Please upload an .xlsx or .xls file."
        )

    max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_MB", 20) * 1024 * 1024
    if getattr(uploaded_file, "size", 0) > max_bytes:
        raise ExcelValidationError(
            f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )


def _normalize_col(name: Any) -> str:
    return str(name).strip().lower().replace("_", " ")


def _map_columns(columns: list[Any]) -> dict[str, str]:
    """Map canonical field names to actual DataFrame column names."""
    normalized_to_actual = {_normalize_col(col): str(col) for col in columns}
    mapping: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            norm_alias = alias.replace("_", " ")
            if norm_alias in normalized_to_actual:
                mapping[canonical] = normalized_to_actual[norm_alias]
                break

    missing = [col.replace("_", " ").title() for col in MANDATORY_COLUMNS if col not in mapping]
    if missing:
        raise ExcelValidationError(
            f"Missing mandatory columns: {', '.join(missing)}. "
            "Required columns: Review ID, Business Name, Business Category, Review Text, Star Rating."
        )
    return mapping


def _clean_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if pd.isna(value):
        return ""
    return str(value).strip()


def _parse_star_rating(value: Any) -> int:
    if value is None or pd.isna(value):
        raise ValueError("Star Rating is required.")
    if isinstance(value, bool):
        raise ValueError("Star Rating must be a number between 1 and 5.")
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid Star Rating '{value}'. Expected an integer between 1 and 5.")
    if not numeric.is_integer():
        raise ValueError(f"Star Rating '{value}' must be a whole number between 1 and 5.")
    rating = int(numeric)
    if rating < 1 or rating > 5:
        raise ValueError(f"Star Rating '{rating}' is out of range. Must be between 1 and 5.")
    return rating


def _parse_review_date(value: Any) -> datetime.date | None:
    if value is None or pd.isna(value) or str(value).strip() == "":
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        raise ValueError(f"Invalid Review Date '{value}'.")
    return parsed.date()


def _serialize_raw_row(row_series: pd.Series) -> dict[str, Any]:
    raw: dict[str, Any] = {}
    for key, val in row_series.items():
        if pd.isna(val):
            raw[str(key)] = None
        elif isinstance(val, (datetime.datetime, datetime.date, pd.Timestamp)):
            raw[str(key)] = val.isoformat()
        else:
            raw[str(key)] = val if isinstance(val, (int, float, bool, str)) else str(val)
    return raw


def parse_excel_file(uploaded_file, existing_review_ids: set[str] | None = None) -> ExcelParseResult:
    """Validate and parse an Excel file into valid rows and row-level errors."""
    validate_uploaded_file(uploaded_file)

    file_name = os.path.basename(uploaded_file.name)
    ext = os.path.splitext(file_name)[1].lower()
    content = uploaded_file.read()
    uploaded_file.seek(0)

    if not content:
        raise ExcelValidationError("The uploaded Excel file is empty.")

    engine = "openpyxl" if ext == ".xlsx" else "xlrd"
    try:
        df = pd.read_excel(io.BytesIO(content), engine=engine)
    except Exception as exc:
        raise ExcelValidationError(f"Failed to read Excel file: {exc}") from exc

    if df.empty and len(df.columns) == 0:
        raise ExcelValidationError("The Excel sheet contains no columns or data.")

    col_map = _map_columns(list(df.columns))
    if df.empty:
        raise ExcelValidationError("The Excel sheet contains headers but no review rows.")

    seen_ids_in_file: set[str] = set()
    existing_ids = existing_review_ids or set()
    result = ExcelParseResult(file_name=file_name, total_rows=len(df))

    for idx, row in df.iterrows():
        excel_row_num = int(idx) + 2  # +1 for 0-index, +1 for header row
        review_id = _clean_str(row.get(col_map["review_id"]))
        business_name = _clean_str(row.get(col_map["business_name"]))
        brand_name = _clean_str(row.get(col_map["brand_name"])) if "brand_name" in col_map else ""
        business_category = _clean_str(row.get(col_map["business_category"]))
        review_text = _clean_str(row.get(col_map["review_text"]))
        reviewer_name = (
            _clean_str(row.get(col_map["reviewer_name"])) if "reviewer_name" in col_map else ""
        )
        location = (
            _clean_str(row.get(col_map["location"])) if "location" in col_map else ""
        )

        # Validate mandatory fields
        if not review_id:
            result.errors.append(
                RowError(excel_row_num, "", "Missing Review ID.")
            )
            continue

        if review_id in seen_ids_in_file:
            result.duplicate_count += 1
            result.errors.append(
                RowError(
                    excel_row_num,
                    review_id,
                    f"Duplicate Review ID '{review_id}' within the uploaded file.",
                    error_type="duplicate_error",
                )
            )
            continue

        if review_id in existing_ids:
            result.duplicate_count += 1
            result.errors.append(
                RowError(
                    excel_row_num,
                    review_id,
                    f"Review ID '{review_id}' already exists in the system.",
                    error_type="duplicate_error",
                )
            )
            continue

        seen_ids_in_file.add(review_id)

        if not business_name:
            result.errors.append(
                RowError(excel_row_num, review_id, "Missing Business Name.")
            )
            continue

        if not business_category:
            result.errors.append(
                RowError(excel_row_num, review_id, "Missing Business Category.")
            )
            continue

        if not review_text:
            result.errors.append(
                RowError(excel_row_num, review_id, "Review Text cannot be blank.")
            )
            continue

        try:
            star_rating = _parse_star_rating(row.get(col_map["star_rating"]))
        except ValueError as exc:
            result.errors.append(RowError(excel_row_num, review_id, str(exc)))
            continue

        try:
            review_date = (
                _parse_review_date(row.get(col_map["review_date"]))
                if "review_date" in col_map
                else None
            )
        except ValueError as exc:
            result.errors.append(RowError(excel_row_num, review_id, str(exc)))
            continue

        result.valid_rows.append(
            ParsedRow(
                row_number=excel_row_num,
                review_id=review_id,
                business_name=business_name,
                brand_name=brand_name,
                business_category=business_category,
                review_text=review_text,
                star_rating=star_rating,
                reviewer_name=reviewer_name,
                review_date=review_date,
                raw_source_data=_serialize_raw_row(row),
                location=location,
            )
        )

    return result
