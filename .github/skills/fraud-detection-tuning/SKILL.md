---
name: fraud-detection-tuning
description: Ergänzt oder kalibriert Signale der erklärbaren Fake-Review-Erkennung (services/shop-api/app/fraud.py), inklusive Tests, Datenschutzprüfung und Doku. Verwenden bei neuen Manipulationsmustern oder zu vielen Fehlalarmen.
---

# Skill: Fake-Review-Erkennung anpassen

## Architektur

- `fraud.assess(...)` → `FraudResult(score ∈ [0,1], reasons: list[str])`
- Aufruf in `routers/reviews.py`; veröffentlicht wird nur bei `sentiment is not None and score < FRAUD_THRESHOLD` (Default 0,5).
- Gründe landen in `Review.fraud_reasons` (nur für Moderation sichtbar) und im Audit-Log.

## Neues Signal hinzufügen

1. **Muster beschreiben** (Angreifer A2 im Bedrohungsmodell): Was macht ein Manipulator anders?
2. **Datenschutz prüfen** (Skill `privacy-review`): Nur vorhandene, pseudonymisierte Daten verwenden.
   Keine IPs, Geräte-Fingerprints oder produktübergreifenden Profile ohne neue Abwägung/DSFA.
3. **Implementieren** in `assess()`:
   ```python
   if <bedingung>:
       result.add(<gewicht 0.1–0.5>, "<signal_name>[:<detail>]")
   ```
   - Name in `snake_case`, für Moderatoren verständlich
   - Benötigte Eingaben als Keyword-Parameter von `assess()`; Datenbankabfragen im Router, nicht in `fraud.py` (bleibt rein und testbar)
4. **Tests** in `tests/test_units.py`: Signal schlägt an **und** ein normales Review bleibt unter der Schwelle.
5. **Doku:** Signaltabelle in `docs/05-ki-sicherheit.md` §5.3.

## Kalibrierung

- Grundlage: Moderationsentscheidungen (`publish`/`reject`) als Labels aus dem Audit-Log.
- Kennzahlen: Precision (Anteil echter Fakes unter markierten), Recall, Moderationslast (Anteil `pending`).
- Ziel: Fehlalarme gering halten – jede Markierung kostet Moderationsaufwand und verzögert echte Reviews.
- Schwelle über `FRAUD_THRESHOLD` (Umgebungsvariable) statt Code ändern.

## Leitplanken

- **Keine automatische Löschung/Sperre** (Art. 22 DSGVO) – nur Weiterleitung an Moderation.
- Erklärbarkeit erhalten: kein Black-Box-Score ohne `reasons`.
- Score bleibt auf `[0, 1]` begrenzt (`FraudResult.add`).

