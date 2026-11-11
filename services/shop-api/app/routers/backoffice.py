from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import verify_chain, write_audit
from ..db import get_db
from ..models import Product, Review
from ..schemas import ModerationDecision, ReviewModeration, SentimentSummary
from ..security import ROLE_ADMIN, ROLE_ANALYST, ROLE_MODERATOR, Principal, require_roles

router = APIRouter(tags=["backoffice"])


def _to_moderation(r: Review) -> ReviewModeration:
    return ReviewModeration(
        id=r.id,
        rating=r.rating,
        title=r.title,
        text=r.text,
        verified_purchase=r.verified_purchase,
        sentiment_label=r.sentiment_label,
        created_at=r.created_at,
        status=r.status,
        sentiment_score=r.sentiment_score,
        fraud_score=r.fraud_score,
        fraud_reasons=json.loads(r.fraud_reasons or "[]"),
    )


@router.get("/moderation/reviews", response_model=list[ReviewModeration])
def moderation_queue(
    review_status: Literal["pending", "published", "rejected"] = "pending",
    limit: int = 50,
    db: Session = Depends(get_db),
    _: Principal = Depends(require_roles(ROLE_MODERATOR, ROLE_ADMIN)),
):
    stmt = (
        select(Review)
        .where(Review.status == review_status)
        .order_by(Review.fraud_score.desc(), Review.created_at)
        .limit(max(1, min(limit, 200)))
    )
    return [_to_moderation(r) for r in db.execute(stmt).scalars()]


@router.post("/moderation/reviews/{review_id}/decision", response_model=ReviewModeration)
def moderate(
    review_id: int,
    body: ModerationDecision,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles(ROLE_MODERATOR, ROLE_ADMIN, mfa=True)),
):
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review nicht gefunden")
    # Vier-Augen-Light: eigene Reviews dürfen nicht selbst moderiert werden.
    if review.author_pseudonym == principal.pseudonym:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Eigene Bewertungen dürfen nicht moderiert werden")
    old = review.status
    review.status = "published" if body.decision == "publish" else "rejected"
    write_audit(
        db,
        principal.pseudonym,
        "review.moderate",
        f"review:{review.id}",
        {"from": old, "to": review.status, "reason": body.reason},
    )
    db.commit()
    return _to_moderation(review)


@router.get("/analytics/products/{product_id}/sentiment", response_model=SentimentSummary)
def sentiment_summary(
    product_id: int,
    db: Session = Depends(get_db),
    _: Principal = Depends(require_roles(ROLE_ANALYST, ROLE_ADMIN)),
):
    """Analysten sehen nur Aggregate, keine Einzeldatensätze/Pseudonyme (Datenminimierung)."""
    if not db.get(Product, product_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produkt nicht gefunden")
    base = select(Review).where(Review.product_id == product_id, Review.status == "published").subquery()
    count, avg = db.execute(select(func.count(), func.avg(base.c.rating))).one()
    rows = db.execute(select(base.c.sentiment_label, func.count()).group_by(base.c.sentiment_label)).all()
    distribution = {str(label or "unknown"): n for label, n in rows}
    return SentimentSummary(
        product_id=product_id,
        review_count=count,
        avg_rating=round(float(avg), 2) if avg is not None else None,
        distribution=distribution,
    )


@router.get("/admin/audit/verify")
def audit_verify(
    db: Session = Depends(get_db),
    _: Principal = Depends(require_roles(ROLE_ADMIN, mfa=True)),
):
    ok, broken_at = verify_chain(db)
    return {"intact": ok, "first_broken_entry": broken_at}

