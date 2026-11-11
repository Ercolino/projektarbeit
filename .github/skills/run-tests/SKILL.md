---
name: run-tests
description: Führt die automatisierten Tests von shop-api und sentiment-service aus und analysiert Fehlschläge. Verwenden nach jeder Codeänderung oder wenn Tests fehlschlagen.
---

# Skill: Tests ausführen

## Ablauf

1. Virtuelle Umgebung prüfen; falls fehlend:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip install -r services\shop-api\requirements-dev.txt
   ```
2. **Jede Suite in ihrem Verzeichnis ausführen** (beide Services haben ein Paket `app` – gemeinsamer Lauf führt zu Importkonflikten):
   ```powershell
   cd services\shop-api;          ..\..\.venv\Scripts\python -m pytest -q -p no:warnings
   cd ..\sentiment-service;       ..\..\.venv\Scripts\python -m pytest -q -p no:warnings
   ```
3. Einzelnen Test: `python -m pytest -q tests/test_api.py::test_name -x -vv`

## Testinfrastruktur (shop-api)

- `tests/conftest.py` setzt Umgebungsvariablen (SQLite `test_shop.db`, Test-Secrets) **vor** dem App-Import.
- Fixture `auth`: `auth.login("sub", "rolle", mfa=True)` / `auth.logout()` – überschreibt `get_current_principal`.
- Fixture `sentiment`: `sentiment["result"] = None` simuliert Ausfall; sonst `SentimentResult("positive", 0.95)`.
- Fixture `client`: legt die DB je Test neu an.
- Echte JWT-Prüfung wird in `tests/test_jwt.py` mit selbst erzeugten RSA-Schlüsseln getestet.

## Fehleranalyse

| Symptom | Ursache / Lösung |
|---|---|
| `ConfigError: Pflicht-Konfiguration fehlt` | Umgebungsvariable fehlt in `conftest.py` |
| `ModuleNotFoundError: app.xyz` | Test im falschen Verzeichnis gestartet |
| 401 statt erwartetem Code | `auth.login(...)` vergessen |
| 403 bei Admin/Moderation | Rolle oder `mfa=True` fehlt |
| Review nicht veröffentlicht | Fraud-Score ≥ 0,5 (z. B. `near_duplicate` + `review_immediately_after_order`) oder Sentiment `None` |

## Regeln

- Tests nie abschwächen, um sie grün zu bekommen – Ursache im Code beheben.
- Neue Sicherheitslogik ⇒ Positiv- **und** Negativtest; Eintrag in `docs/08-testnachweis.md`.
- Keine echten personenbezogenen Daten in Testdaten.

