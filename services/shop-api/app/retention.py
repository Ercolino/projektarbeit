"""Lösch-Job nach Löschkonzept (docs/04-datenschutzkonzept.md, Abschnitt 4.6).

- Bestellungen: Löschung nach Ablauf der Aufbewahrungsfrist (§ 257 HGB / § 147 AO).
- Audit-Log: Löschung nach 1 Jahr. Die Hash-Kette bleibt prüfbar, weil für das
  gelöschte Segment ein ``AuditAnchor`` (letzter Hash + Segment-Prüfsumme) entsteht.

Fail secure: Ist die Hash-Kette bereits gebrochen, wird NICHTS gelöscht – sonst
würden Spuren einer Manipulation vernichtet.

Aufruf (Cron / Container-Apps-Job / ``docker compose run --rm retention``)::

    python -m app.retention [--dry-run]

Der Job benötigt nur ``DATABASE_URL`` (Least Privilege: kein Pseudonym-Schlüssel,
kein Service-Token).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session

from .audit import verify_chain, write_audit
from .config import ConfigError, _read
from .db import Base
from .models import AuditAnchor, AuditLog, Order, utcnow

log = logging.getLogger("shop-api.retention")

SYSTEM_ACTOR = "system:retention"
# Untergrenzen schützen vor versehentlicher Löschung aufbewahrungspflichtiger Daten.
MIN_ORDER_RETENTION_DAYS = 6 * 365   # § 257 HGB (Handelsbriefe)
MIN_AUDIT_RETENTION_DAYS = 180
DEFAULT_ORDER_RETENTION_DAYS = 8 * 365 + 2  # § 147 AO (Buchungsbelege), inkl. Schalttage
DEFAULT_AUDIT_RETENTION_DAYS = 365


class RetentionError(RuntimeError):
    pass


@dataclass(frozen=True)
class RetentionResult:
    orders_deleted: int
    audit_entries_deleted: int
    dry_run: bool


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _expired_audit_prefix(db: Session, cutoff: datetime) -> list[AuditLog]:
    """Nur ein zusammenhängender Anfang der Kette darf gelöscht werden."""
    segment: list[AuditLog] = []
    for entry in db.execute(select(AuditLog).order_by(AuditLog.id)).scalars():
        if _aware(entry.ts) >= cutoff:
            break
        segment.append(entry)
    return segment


def purge_expired(
    db: Session,
    *,
    order_retention_days: int,
    audit_retention_days: int,
    now: datetime | None = None,
    dry_run: bool = False,
) -> RetentionResult:
    now = now or utcnow()
    ok, broken_at = verify_chain(db)
    if not ok:
        raise RetentionError(f"Audit-Hash-Kette gebrochen (Eintrag {broken_at}) – Löschung abgebrochen")

    order_cutoff = now - timedelta(days=order_retention_days)
    audit_cutoff = now - timedelta(days=audit_retention_days)

    orders_expired = db.execute(
        select(func.count()).select_from(Order).where(Order.created_at < order_cutoff)
    ).scalar_one()
    segment = _expired_audit_prefix(db, audit_cutoff)

    if dry_run:
        return RetentionResult(orders_expired, len(segment), True)

    if orders_expired:
        db.execute(delete(Order).where(Order.created_at < order_cutoff))

    if segment:
        digest = hashlib.sha256("".join(e.hash for e in segment).encode()).hexdigest()
        db.add(
            AuditAnchor(
                first_id=segment[0].id,
                last_id=segment[-1].id,
                entry_count=len(segment),
                last_hash=segment[-1].hash,
                segment_digest=digest,
            )
        )
        db.execute(delete(AuditLog).where(AuditLog.id <= segment[-1].id))
        db.flush()

    write_audit(
        db,
        SYSTEM_ACTOR,
        "retention.purge",
        "shop-db",
        {"orders_deleted": orders_expired, "audit_entries_deleted": len(segment)},
    )
    db.commit()
    return RetentionResult(orders_expired, len(segment), False)


def _days(name: str, default: int, minimum: int) -> int:
    value = int(_read(name, str(default)))
    if value < minimum:
        raise ConfigError(f"{name} darf {minimum} Tage nicht unterschreiten")
    return value


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
    parser = argparse.ArgumentParser(description="Lösch-Job nach Löschkonzept")
    parser.add_argument("--dry-run", action="store_true", help="Nur zählen, nichts löschen")
    args = parser.parse_args(argv)

    try:
        engine = create_engine(_read("DATABASE_URL"), pool_pre_ping=True)
        order_days = _days("ORDER_RETENTION_DAYS", DEFAULT_ORDER_RETENTION_DAYS, MIN_ORDER_RETENTION_DAYS)
        audit_days = _days("AUDIT_RETENTION_DAYS", DEFAULT_AUDIT_RETENTION_DAYS, MIN_AUDIT_RETENTION_DAYS)
    except (ConfigError, ValueError) as exc:
        log.error("Konfigurationsfehler: %s", exc)
        return 2

    Base.metadata.create_all(engine)
    with Session(engine) as db:
        try:
            result = purge_expired(
                db, order_retention_days=order_days, audit_retention_days=audit_days, dry_run=args.dry_run
            )
        except RetentionError as exc:
            db.rollback()
            # Exit-Code != 0 -> Alarm im Monitoring (SIEM-Use-Case Audit-Integrität)
            log.error("%s", exc)
            return 1
    log.info("Lösch-Job abgeschlossen: %s", json.dumps(asdict(result)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

