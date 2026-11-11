---
name: secure-api-endpoint
description: Checkliste und Muster zum sicheren Hinzufügen oder Ändern von FastAPI-Endpunkten in der shop-api (Authentifizierung, RBAC, MFA, Validierung, BOLA-Schutz, Sanitizing, Audit, Tests). Verwenden bei jedem neuen oder geänderten Endpunkt.
---

# Skill: Sicherer API-Endpunkt

## Checkliste (OWASP API Top 10)

| # | Prüfpunkt | Umsetzung |
|---|---|---|
| 1 | Authentifizierung | `Depends(get_current_principal)` oder `Depends(require_roles(...))` |
| 2 | Funktions-Autorisierung (API5) | Minimal nötige Rolle; privilegierte Schreibaktionen mit `mfa=True` |
| 3 | Objekt-Autorisierung / BOLA (API1) | Abfragen auf `principal.pseudonym` filtern, nicht nur auf ID aus URL |
| 4 | Eingabevalidierung / Mass Assignment (API3) | Schema erbt `StrictModel`, `Field(min_length, max_length, ge, le)`, `Literal[...]` für Enums |
| 5 | Ausgabe-Minimierung (API3) | Eigenes Response-Schema ohne Pseudonym/interne Felder |
| 6 | Ressourcenbegrenzung (API4) | `limit = max(1, min(limit, 100))`; Gateway-Rate-Limit greift für `/api/` |
| 7 | Freitext | `sanitize_text()` → `redact_pii()` |
| 8 | Audit | `write_audit(db, principal.pseudonym, "bereich.aktion", "typ:id", {...})` **vor** `db.commit()` |
| 9 | Fehlerbehandlung | `HTTPException` mit generischer deutscher Meldung, keine internen Details |
| 10 | Router registrieren | `app.include_router(..., prefix="/api/v1")` in `main.py` |
| 11 | Tests | 401 ohne Login, 403 falsche Rolle / ohne MFA, 422 bei Zusatzfeldern, Erfolgsfall, fremdes Objekt |
| 12 | Doku | Rechtematrix in `docs/03-sicherheitskonzept.md` §3.3, ggf. STRIDE, Testnachweis |

## Muster

```python
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..db import get_db
from ..privacy import redact_pii, sanitize_text
from ..schemas import StrictModel
from ..security import ROLE_CUSTOMER, Principal, require_roles

router = APIRouter(tags=["beispiel"])


class NoteIn(StrictModel):
    text: str = Field(min_length=1, max_length=1000)


@router.post("/notes", status_code=status.HTTP_201_CREATED)
def create_note(
    body: NoteIn,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles(ROLE_CUSTOMER)),
):
    text, _ = redact_pii(sanitize_text(body.text))
    note = Note(owner=principal.pseudonym, text=text)
    db.add(note)
    db.flush()
    write_audit(db, principal.pseudonym, "note.create", f"note:{note.id}")
    db.commit()
    return {"id": note.id}
```

## Testmuster

```python
def test_note_requires_login(client, auth):
    auth.logout()
    assert client.post("/api/v1/notes", json={"text": "x"}).status_code == 401

def test_note_rejects_extra_fields(client, auth):
    auth.login("alice", "customer")
    assert client.post("/api/v1/notes", json={"text": "x", "owner": "bob"}).status_code == 422
```

## Anti-Patterns

- `GET /orders/{id}` ohne Prüfung des Eigentümers
- Rückgabe von ORM-Objekten ohne `response_model`
- `dict`/`Any` als Request-Body
- Rolle aus Request-Body oder Header statt aus dem Token


