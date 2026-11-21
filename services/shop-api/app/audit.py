"""Manipulationserkennbares Audit-Log über eine SHA-256-Hash-Kette.

Jeder Eintrag enthält den Hash seines Vorgängers. Wird ein Eintrag nachträglich
verändert oder gelöscht, bricht die Kette und ``verify_chain`` schlägt fehl.
Für Produktion: Logs zusätzlich in ein WORM-Storage / SIEM exportieren.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditAnchor, AuditLog, utcnow

GENESIS = "0" * 64


def _ts(dt: datetime) -> str:
    # Normalisierung, da DBs Zeitzonen unterschiedlich zurückgeben.
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _digest(prev_hash: str, ts: str, actor: str, action: str, target: str, details: str) -> str:
    payload = "|".join([prev_hash, ts, actor, action, target, details])
    return hashlib.sha256(payload.encode()).hexdigest()


def latest_anchor(db: Session) -> AuditAnchor | None:
    return db.execute(select(AuditAnchor).order_by(AuditAnchor.id.desc()).limit(1)).scalar_one_or_none()


def chain_start(db: Session) -> tuple[str, int]:
    """Startwert der Kette: GENESIS oder letzter Hash des jüngsten gelöschten Segments."""
    anchor = latest_anchor(db)
    return (anchor.last_hash, anchor.last_id) if anchor else (GENESIS, 0)


def write_audit(db: Session, actor: str, action: str, target: str, details: dict | None = None) -> AuditLog:
    # FOR UPDATE serialisiert parallele Schreiber (PostgreSQL), damit die Kette nicht verzweigt.
    last = db.execute(
        select(AuditLog).order_by(AuditLog.id.desc()).limit(1).with_for_update()
    ).scalar_one_or_none()
    prev_hash = last.hash if last else chain_start(db)[0]
    ts = utcnow()
    details_json = json.dumps(details or {}, sort_keys=True, ensure_ascii=False)
    entry = AuditLog(
        ts=ts,
        actor=actor,
        action=action,
        target=target,
        details=details_json,
        prev_hash=prev_hash,
        hash=_digest(prev_hash, _ts(ts), actor, action, target, details_json),
    )
    db.add(entry)
    db.flush()
    return entry


def verify_chain(db: Session) -> tuple[bool, int | None]:
    """Gibt (ok, id_des_ersten_fehlerhaften_eintrags) zurück."""
    prev, anchored_until = chain_start(db)
    for entry in db.execute(select(AuditLog).order_by(AuditLog.id)).scalars():
        expected = _digest(prev, _ts(entry.ts), entry.actor, entry.action, entry.target, entry.details)
        # Einträge mit ID <= Anker dürften nach der Löschung nicht mehr existieren.
        if entry.id <= anchored_until or entry.prev_hash != prev or entry.hash != expected:
            return False, entry.id
        prev = entry.hash
    return True, None





