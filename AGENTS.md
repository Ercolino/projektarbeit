# AGENTS.md – Leitfaden für KI-Coding-Agenten

Dieses Repository ist ein **Security-by-Design-Prototyp** (Projektarbeit IT-Sicherheit):
Online-Shop mit Produktbewertungen, Sentiment-Analyse und Fake-Review-Erkennung.
Sicherheit und Datenschutz haben **Vorrang vor Funktionsumfang**.

## Projektkarte

| Pfad | Inhalt |
|---|---|
| `services/shop-api/` | FastAPI: Produkte, Bestellungen, Reviews, Moderation, Analytics, DSGVO-Endpunkte |
| `services/shop-api/app/security.py` | JWT-Validierung (OIDC/JWKS), RBAC `require_roles(..., mfa=)` |
| `services/shop-api/app/privacy.py` | Pseudonymisierung (HMAC), HTML-Sanitizing, PII-Schwärzung |
| `services/shop-api/app/fraud.py` | Erklärbare Fake-Review-Heuristik |
| `services/shop-api/app/audit.py` | Audit-Log mit SHA-256-Hash-Kette |
| `services/sentiment-service/` | Interner Klassifikator, Backends `lexicon` / `transformers` / `llm` |
| `infra/gateway/nginx.conf` | TLS, Security-Header, Rate-Limits, Pfad-Allow-List |
| `infra/keycloak/` | Realm-Export (Rollen, PKCE, MFA, Brute-Force-Schutz), Cloud-Image |
| `infra/terraform/azure/` | Cloud-Infrastruktur (EU-Region, VNet, Private Endpoints, Key Vault) |
| `docker-compose.yml` | Lokale Bereitstellung mit 6 segmentierten Netzen |
| `docs/` | Architektur, STRIDE, Sicherheits-/Datenschutz-/Betriebskonzept, Testnachweis |
| `.github/skills/` | Wiederverwendbare Agent-Skills (siehe unten) |

## Befehle

```powershell
# Einrichtung (einmalig)
python -m venv .venv
.\.venv\Scripts\pip install -r services\shop-api\requirements-dev.txt

# Tests (jeweils im Service-Verzeichnis, da beide ein Paket "app" haben)
cd services\shop-api;        ..\..\.venv\Scripts\python -m pytest -q
cd services\sentiment-service; ..\..\.venv\Scripts\python -m pytest -q

# Lokale Secrets + Dev-Zertifikat
.\.venv\Scripts\python scripts\init_secrets.py

# Stack starten (Docker erforderlich)
docker compose up -d --build

# Lösch-Job (Löschkonzept), z. B. täglich per Taskplaner/Cron
docker compose --profile jobs run --rm retention
```

Linux/macOS: `.venv/bin/python` statt `.\.venv\Scripts\python`.

## Verbindliche Regeln (MUST)

1. **Tests grün halten.** Nach jeder Codeänderung beide Testsuites ausführen. Neue Sicherheitslogik braucht einen Test, der auch den *Negativfall* prüft.
2. **Keine Secrets im Code oder Repo.** Konfiguration nur über `get_settings()` / `_read()` (unterstützt `*_FILE`). Keine Default-Passwörter. `secrets/`, Zertifikate, `*.tfvars` niemals committen.
3. **Jeder neue Endpunkt** hat eine explizite Autorisierung (`require_roles` oder `get_current_principal`) – außer bewusst öffentliche Lese-Endpunkte. Siehe Skill `secure-api-endpoint`.
4. **Eingabe-Schemas** erben von `StrictModel` (`extra="forbid"`) und haben Längen-/Wertebereichsgrenzen.
5. **Keine personenbezogenen Daten** (Name, E-Mail, IP, Subject-ID) in der Shop-DB oder in Logs. Nutzer nur über `principal.pseudonym`.
6. **Freitext** immer durch `sanitize_text()` und `redact_pii()`, bevor er gespeichert oder an den Sentiment-Service gesendet wird.
7. **Fail secure:** Bei Fehlern/Unsicherheit wird nicht veröffentlicht oder freigegeben, sondern abgelehnt bzw. in die Moderation gegeben.
8. **Abhängigkeiten** nur mit fester Version (`==`) und vorher auf CVEs prüfen. Siehe Skill `dependency-cve-check`.
9. **Sicherheitsrelevante Aktionen** (Moderation, Löschung, Export, Admin-Aktionen) über `write_audit()` protokollieren.
10. **Doku synchron halten:** Änderungen an Sicherheit/Datenschutz/Infrastruktur in `docs/` nachziehen. Siehe Skill `docs-sync`.

## Verboten (MUST NOT)

- JWT-Prüfung abschwächen (`verify_signature=False`, `HS*`-Algorithmen, Audience/Issuer weglassen)
- `trust_remote_code=True`, Pickle-/`.bin`-Modelle laden oder Modelle ohne gepinnte Revision verwenden
- Rohe SQL-Strings mit Benutzereingaben
- Docker-Härtung entfernen (`read_only`, `cap_drop`, `no-new-privileges`, Non-root) oder Netze von `internal` auf öffentlich umstellen
- Nicht-EU-Regionen in Terraform oder das Image-Tag `latest`
- Stacktraces oder Eingabewerte in API-Fehlermeldungen zurückgeben

## Code-Stil

- Python 3.11+, `from __future__ import annotations`, Typ-Hints, SQLAlchemy 2.0 (`Mapped`, `select()`)
- Kommentare und Fehlermeldungen auf Deutsch, Bezeichner auf Englisch
- Kleine, fokussierte Änderungen; keine Umformatierung unbeteiligter Dateien
- Terraform: `terraform fmt`, Ressourcen mit `tags = local.tags`

## Skills

| Skill | Wann verwenden |
|---|---|
| [`run-tests`](.github/skills/run-tests/SKILL.md) | Tests ausführen, Fehler analysieren |
| [`secure-api-endpoint`](.github/skills/secure-api-endpoint/SKILL.md) | Neuen API-Endpunkt hinzufügen oder ändern |
| [`threat-model-update`](.github/skills/threat-model-update/SKILL.md) | Neue Komponente, Datenfluss oder Funktion → STRIDE aktualisieren |
| [`privacy-review`](.github/skills/privacy-review/SKILL.md) | Neue personenbezogene Daten, Zwecke, Empfänger oder Löschfristen |
| [`dependency-cve-check`](.github/skills/dependency-cve-check/SKILL.md) | Paket hinzufügen/aktualisieren, CVE-Meldungen |
| [`fraud-detection-tuning`](.github/skills/fraud-detection-tuning/SKILL.md) | Fake-Review-Signale ergänzen oder Gewichte anpassen |
| [`sentiment-backend`](.github/skills/sentiment-backend/SKILL.md) | Sentiment-Backend/Modell/LLM einbinden oder ändern |
| [`infra-change`](.github/skills/infra-change/SKILL.md) | Änderungen an Compose, nginx, Keycloak oder Terraform |
| [`security-audit`](.github/skills/security-audit/SKILL.md) | Review eines Branches/PRs auf Sicherheitsmängel |
| [`incident-response`](.github/skills/incident-response/SKILL.md) | Sicherheitsvorfall analysieren, Runbook anwenden |
| [`docs-sync`](.github/skills/docs-sync/SKILL.md) | Doku nach Code-/Infra-Änderungen nachziehen |

## Definition of Done

- [ ] Beide Testsuites grün, neue Tests für neue Logik (inkl. Negativfälle)
- [ ] Keine neuen Abhängigkeiten mit bekannten CVEs
- [ ] Autorisierung, Validierung, Sanitizing, Audit berücksichtigt
- [ ] `docs/` aktualisiert (Bedrohungsmodell, Konzepte, Testnachweis)
- [ ] Keine Secrets, keine PII in Code, Logs oder Testdaten

