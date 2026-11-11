"""API-Schemas mit strikter Eingabevalidierung (Allow-List-Ansatz)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    # Unbekannte Felder ablehnen -> verhindert Mass Assignment (OWASP API3).
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProductIn(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    price_cents: int = Field(ge=0, le=10_000_000)


class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    price_cents: int


class OrderIn(StrictModel):
    product_id: int = Field(gt=0)


class OrderOut(BaseModel):
    id: int
    product_id: int
    created_at: datetime


class ReviewIn(StrictModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field(min_length=3, max_length=120)
    text: str = Field(min_length=10, max_length=4000)


class ReviewPublic(BaseModel):
    """Öffentliche Sicht: kein Pseudonym, keine Fraud-Details."""

    id: int
    rating: int
    title: str
    text: str
    verified_purchase: bool
    sentiment_label: str | None
    created_at: datetime


class ReviewModeration(ReviewPublic):
    status: str
    sentiment_score: float | None
    fraud_score: float
    fraud_reasons: list[str]


class ModerationDecision(StrictModel):
    decision: Literal["publish", "reject"]
    reason: str = Field(min_length=3, max_length=500)


class SentimentSummary(BaseModel):
    product_id: int
    review_count: int
    avg_rating: float | None
    distribution: dict[str, int]

