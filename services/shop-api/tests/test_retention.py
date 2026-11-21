"""Tests für den Lösch-Job (Löschkonzept, RR13)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app import retention
from app.audit import verify_chain, write_audit
from app.db import Base
from app.models import AuditAnchor, AuditLog, Order, Product
from app.retention import RetentionError, purge_expired

NOW = datetime(2026, 11, 21, tzinfo=timezone.utc)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Product(id=1, name="Testprodukt", price_cents=100))
        session.commit()
        yield session


def _audit_at(db: Session, ts: datetime, action: str = "test.action") -> AuditLog:
    """Audit-Eintrag mit festem Zeitstempel (Hash wird korrekt berechnet)."""
    import app.audit as audit_mod

    original = audit_mod.utcnow
    audit_mod.utcnow = lambda: ts
    try:
        entry = write_audit(db, "tester", action, "target")
    finally:
        audit_mod.utcnow = original
    db.commit()
    return entry


def _count(db: Session, model) -> int:
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def test_purges_only_expired_orders(db):
    db.add_all(
        [
            Order(user_pseudonym="p1", product_id=1, created_at=NOW - timedelta(days=3000)),
            Order(user_pseudonym="p2", product_id=1, created_at=NOW - timedelta(days=10)),
        ]
    )
    db.commit()
    result = purge_expired(db, order_retention_days=2922, audit_retention_days=365, now=NOW)
    assert result.orders_deleted == 1
    remaining = db.execute(select(Order)).scalars().all()
    assert [o.user_pseudonym for o in remaining] == ["p2"]


def test_audit_purge_keeps_chain_verifiable(db):
    _audit_at(db, NOW - timedelta(days=500), "old.1")
    _audit_at(db, NOW - timedelta(days=400), "old.2")
    _audit_at(db, NOW - timedelta(days=10), "recent")

    result = purge_expired(db, order_retention_days=2922, audit_retention_days=365, now=NOW)

    assert result.audit_entries_deleted == 2
    actions = [e.action for e in db.execute(select(AuditLog).order_by(AuditLog.id)).scalars()]
    assert actions == ["recent", "retention.purge"]
    anchor = db.execute(select(AuditAnchor)).scalar_one()
    assert anchor.entry_count == 2 and len(anchor.segment_digest) == 64
    assert verify_chain(db) == (True, None)
    # Neue Einträge nach der Löschung setzen die Kette korrekt fort.
    write_audit(db, "tester", "after", "target")
    db.commit()
    assert verify_chain(db) == (True, None)


def test_full_audit_purge_continues_from_anchor(db):
    _audit_at(db, NOW - timedelta(days=500))
    purge_expired(db, order_retention_days=2922, audit_retention_days=365, now=NOW)
    # Nur der Protokolleintrag des Jobs bleibt; er beginnt beim Anker statt bei GENESIS.
    assert _count(db, AuditLog) == 1
    assert verify_chain(db) == (True, None)


def test_tampered_chain_blocks_purge(db):
    """Fail secure: bei gebrochener Kette wird nichts gelöscht."""
    old = _audit_at(db, NOW - timedelta(days=500))
    _audit_at(db, NOW - timedelta(days=10))
    db.add(Order(user_pseudonym="p1", product_id=1, created_at=NOW - timedelta(days=3000)))
    old.details = '{"manipuliert": true}'
    db.commit()

    with pytest.raises(RetentionError):
        purge_expired(db, order_retention_days=2922, audit_retention_days=365, now=NOW)
    db.rollback()
    assert _count(db, AuditLog) == 2
    assert _count(db, Order) == 1
    assert _count(db, AuditAnchor) == 0


def test_reinserted_old_entry_is_detected(db):
    """Ein Eintrag mit ID innerhalb des gelöschten Segments ist eine Manipulation."""
    _audit_at(db, NOW - timedelta(days=500))
    _audit_at(db, NOW - timedelta(days=10))
    purge_expired(db, order_retention_days=2922, audit_retention_days=365, now=NOW)
    db.add(AuditLog(id=1, ts=NOW, actor="x", action="x", target="x", details="{}", prev_hash="0" * 64, hash="f" * 64))
    db.commit()
    assert verify_chain(db) == (False, 1)


def test_dry_run_deletes_nothing(db):
    _audit_at(db, NOW - timedelta(days=500))
    db.add(Order(user_pseudonym="p1", product_id=1, created_at=NOW - timedelta(days=3000)))
    db.commit()
    result = purge_expired(db, order_retention_days=2922, audit_retention_days=365, now=NOW, dry_run=True)
    assert (result.orders_deleted, result.audit_entries_deleted, result.dry_run) == (1, 1, True)
    assert _count(db, Order) == 1 and _count(db, AuditLog) == 1


def test_retention_below_legal_minimum_is_rejected(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("ORDER_RETENTION_DAYS", "30")
    assert retention.main([]) == 2


