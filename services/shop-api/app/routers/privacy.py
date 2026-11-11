"""Betroffenenrechte nach DSGVO (Art. 15 Auskunft, Art. 17 Löschung, Art. 20 Portabilität)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..db import get_db
from ..models import Order, Review
from ..security import Principal, get_current_principal

router = APIRouter(prefix="/me", tags=["privacy"])


@router.get("/data")
def export_my_data(db: Session = Depends(get_db), principal: Principal = Depends(get_current_principal)):
    orders = db.execute(select(Order).where(Order.user_pseudonym == principal.pseudonym)).scalars().all()
    reviews = db.execute(select(Review).where(Review.author_pseudonym == principal.pseudonym)).scalars().all()
    write_audit(db, principal.pseudonym, "privacy.export", "self")
    db.commit()
    return {
        "hinweis": "Stammdaten (Name, E-Mail) verwaltet der Identity Provider; Export dort möglich.",
        "orders": [{"id": o.id, "product_id": o.product_id, "created_at": o.created_at.isoformat()} for o in orders],
        "reviews": [
            {
                "id": r.id,
                "product_id": r.product_id,
                "rating": r.rating,
                "title": r.title,
                "text": r.text,
                "status": r.status,
                "sentiment_label": r.sentiment_label,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
    }


@router.delete("/data", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_data(db: Session = Depends(get_db), principal: Principal = Depends(get_current_principal)):
    # Reviews werden gelöscht. Bestellungen unterliegen ggf. handels-/steuerrechtlichen
    # Aufbewahrungspflichten (§ 257 HGB, § 147 AO) -> bleiben pseudonymisiert erhalten
    # und werden nach Fristablauf durch einen Lösch-Job entfernt (siehe Löschkonzept).
    result = db.execute(delete(Review).where(Review.author_pseudonym == principal.pseudonym))
    write_audit(db, principal.pseudonym, "privacy.erase", "self", {"reviews_deleted": result.rowcount})
    db.commit()

