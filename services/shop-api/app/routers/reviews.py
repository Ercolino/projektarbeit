from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import fraud, sentiment_client
from ..audit import write_audit
from ..config import Settings, get_settings
from ..db import get_db
from ..models import Order, Product, Review
from ..privacy import redact_pii, sanitize_text
from ..schemas import ReviewIn, ReviewPublic
from ..security import ROLE_CUSTOMER, Principal, require_roles

router = APIRouter(tags=["reviews"])


@router.get("/products/{product_id}/reviews", response_model=list[ReviewPublic])
def list_reviews(product_id: int, limit: int = 20, offset: int = 0, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    stmt = (
        select(Review)
        .where(Review.product_id == product_id, Review.status == "published")
        .order_by(Review.created_at.desc())
        .limit(limit)
        .offset(max(0, offset))
    )
    return db.execute(stmt).scalars().all()


@router.post("/products/{product_id}/reviews", response_model=ReviewPublic, status_code=status.HTTP_201_CREATED)
def create_review(
    product_id: int,
    body: ReviewIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: Principal = Depends(require_roles(ROLE_CUSTOMER)),
):
    if not db.get(Product, product_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produkt nicht gefunden")

    # 1) Nur verifizierte Käufer dürfen bewerten (erschwert Fake-Reviews massiv).
    order = db.execute(
        select(Order)
        .where(Order.user_pseudonym == principal.pseudonym, Order.product_id == product_id)
        .order_by(Order.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Nur Käufer dieses Produkts dürfen bewerten")

    # 2) Eingaben bereinigen: HTML entfernen (XSS) + PII schwärzen (Datenschutz Dritter).
    title, title_pii = redact_pii(sanitize_text(body.title))
    text, text_pii = redact_pii(sanitize_text(body.text))
    if len(text) < 10:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Bewertungstext zu kurz")

    # 3) Sentiment-Analyse (nur bereinigter Text verlässt den Service).
    sentiment = sentiment_client.analyze(f"{title}. {text}", settings)

    # 4) Betrugsheuristik
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    count_24h = db.execute(
        select(func.count()).select_from(Review).where(
            Review.author_pseudonym == principal.pseudonym, Review.created_at >= since
        )
    ).scalar_one()
    recent_texts = list(
        db.execute(
            select(Review.text).where(Review.product_id == product_id).order_by(Review.created_at.desc()).limit(200)
        ).scalars()
    )
    assessment = fraud.assess(
        text=text,
        rating=body.rating,
        sentiment_label=sentiment.label if sentiment else None,
        reviews_by_author_last_24h=count_24h,
        recent_texts_same_product=recent_texts,
        order_created_at=order.created_at,
        max_reviews_per_day=settings.max_reviews_per_day,
    )
    reasons = list(assessment.reasons)
    if title_pii or text_pii:
        reasons.append("pii_redacted:" + ",".join(sorted(set(title_pii + text_pii))))
    if sentiment is None:
        reasons.append("sentiment_unavailable")

    # 5) Fail-safe: Veröffentlichung nur, wenn Analyse ok und Score unter Schwelle.
    publish = sentiment is not None and assessment.score < settings.fraud_threshold

    review = Review(
        product_id=product_id,
        author_pseudonym=principal.pseudonym,
        rating=body.rating,
        title=title,
        text=text,
        verified_purchase=True,
        sentiment_label=sentiment.label if sentiment else None,
        sentiment_score=sentiment.score if sentiment else None,
        fraud_score=assessment.score,
        fraud_reasons=json.dumps(reasons),
        status="published" if publish else "pending",
    )
    db.add(review)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Produkt wurde bereits bewertet") from None

    write_audit(
        db,
        principal.pseudonym,
        "review.create",
        f"review:{review.id}",
        {"status": review.status, "fraud_score": assessment.score, "reasons": reasons},
    )
    db.commit()
    return review

