from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator

SentimentLiteral = Literal["Positive", "Negative", "Neutral", "Mixed"]
ImportanceLiteral = Literal["High", "Medium", "Low"]


class AttributeAnalysisItem(BaseModel):
    attribute_name: str = Field(..., min_length=1, max_length=150)
    parent_attribute: str | None = Field(default="")
    attribute_category: str = Field(default="General", max_length=100)
    sentiment: SentimentLiteral
    confidence: float = Field(..., ge=0.0, le=1.0)
    customer_feedback: str = Field(..., min_length=1)
    evidence_text: str = Field(default="")
    importance: ImportanceLiteral = Field(default="Medium")
    recommended_improvement_area: str | None = Field(default=None)

    @field_validator("parent_attribute", mode="before")
    @classmethod
    def _coerce_parent(cls, v):
        return "" if v is None else str(v).strip()

    @field_validator("attribute_category", mode="before")
    @classmethod
    def _coerce_category(cls, v):
        return "General" if not v else str(v).strip()


class ReviewAnalysisResult(BaseModel):
    overall_sentiment: SentimentLiteral
    overall_confidence: float = Field(..., ge=0.0, le=1.0)
    customer_experience: str = Field(..., min_length=1)
    key_topics: list[str] = Field(default_factory=list)
    positive_aspects: list[str] = Field(default_factory=list)
    negative_aspects: list[str] = Field(default_factory=list)
    customer_intent: str = Field(default="Share customer feedback")
    complaint_category: str = Field(default="None")
    ai_analysis: str = Field(..., min_length=1)
    attributes: list[AttributeAnalysisItem] = Field(default_factory=list)
