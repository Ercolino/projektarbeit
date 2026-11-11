from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..db import get_db
from ..models import Order, Product
from ..privacy import sanitize_text
from ..schemas import OrderIn, OrderOut, ProductIn, ProductOut
from ..security import ROLE_ADMIN, ROLE_CUSTOMER, Principal, require_roles

router = APIRouter(tags=["shop"])


@router.get("/products", response_model=list[ProductOut])
def list_products(limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))  # Paginierung begrenzen (Ressourcen-Schutz)
    return db.execute(select(Product).order_by(Product.id).limit(limit).offset(max(0, offset))).scalars().all()


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produkt nicht gefunden")
    return product


@router.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    body: ProductIn,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles(ROLE_ADMIN, mfa=True)),
):
    product = Product(
        name=sanitize_text(body.name),
        description=sanitize_text(body.description),
        price_cents=body.price_cents,
    )
    db.add(product)
    db.flush()
    write_audit(db, principal.pseudonym, "product.create", f"product:{product.id}")
    db.commit()
    return product


@router.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    body: OrderIn,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles(ROLE_CUSTOMER)),
):
    """Simulierter Kauf (bewusst ohne Zahlungsabwicklung -> kein PCI-DSS-Scope)."""
    if not db.get(Product, body.product_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produkt nicht gefunden")
    order = Order(user_pseudonym=principal.pseudonym, product_id=body.product_id)
    db.add(order)
    db.commit()
    return order


@router.get("/orders/me", response_model=list[OrderOut])
def my_orders(db: Session = Depends(get_db), principal: Principal = Depends(require_roles(ROLE_CUSTOMER))):
    # Objekt-Autorisierung (BOLA-Schutz): nur eigene Bestellungen.
    return db.execute(select(Order).where(Order.user_pseudonym == principal.pseudonym)).scalars().all()

