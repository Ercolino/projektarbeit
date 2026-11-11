---
name: security-audit
description: Systematisches Security-Review eines Branches, Pull Requests oder des gesamten Repos gegen die Projektregeln, OWASP Top 10, OWASP API Top 10 und OWASP LLM Top 10. Liefert priorisierte Befunde mit Fundstelle und Fix-Vorschlag.
---

# Skill: Security-Audit

## Vorgehen

1. **Umfang bestimmen:** geänderte Dateien (`git --no-pager diff --name-only main...HEAD`) oder gesamtes Repo.
2. **Automatisierte Checks** (sofern verfügbar):
   ```powershell
   .\.venv\Scripts\pip install bandit pip-audit
   .\.venv\Scripts\bandit -r services -x "*/tests/*" -ll
   .\.venv\Scripts\pip-audit -r services\shop-api\requirements.txt
   ```
3. **Manuelle Prüfung** anhand der Checkliste unten.
4. **Tests** ausführen (Skill `run-tests`).
5. **Bericht** im Format unten erstellen.

## Checkliste

| Bereich | Prüfen |
|---|---|
| AuthN | JWT-Prüfung unverändert (Algorithmen, `aud`, `iss`, Pflicht-Claims, Längenlimit) |
| AuthZ | Jeder Endpunkt mit `require_roles`/`get_current_principal`; BOLA-Filter auf Pseudonym; MFA für privilegierte Schreibaktionen |
| Eingaben | `StrictModel`, Grenzen, `Literal`; Freitext durch `sanitize_text` + `redact_pii` |
| Ausgaben | `response_model` ohne interne Felder; generische Fehlermeldungen |
| Daten | Keine PII/Secrets in DB, Logs, Tests, Commits |
| Krypto | Keine eigenen Krypto-Primitiven; `secrets`/`hmac.compare_digest` statt `random`/`==` |
| Injection | Keine String-SQL, kein `eval`/`exec`/`pickle`/`yaml.load`/`subprocess(shell=True)` |
| SSRF | Keine benutzergesteuerten URLs; `follow_redirects=False` |
| Fail secure | Fehlerpfade veröffentlichen/freigeben nichts |
| Audit | Sicherheitsrelevante Aktionen mit `write_audit` |
| KI | `trust_remote_code=False`, safetensors, Revision gepinnt, Output-Allow-List |
| Abhängigkeiten | Feste Versionen, keine bekannten CVEs |
| Infra | Härtung, `internal`-Netze, keine neuen Ports, EU-Region, kein `latest` |
| Doku | Bedrohungsmodell/Konzepte/Testnachweis aktualisiert |

## Berichtsformat

```markdown
## Security-Review <Branch/PR> – <Datum>

| # | Schwere | Kategorie | Fundstelle | Befund | Empfehlung |
|---|---|---|---|---|---|
| 1 | Hoch | OWASP API1 BOLA | routers/x.py:42 | Objekt ohne Eigentümerprüfung geladen | Filter auf principal.pseudonym |

**Fazit:** freigegeben / freigegeben mit Auflagen / nicht freigegeben
```

Schwere: **Kritisch** (ausnutzbar, hoher Schaden) · **Hoch** · **Mittel** · **Niedrig** · **Info**.
Befunde mit Schwere ≥ Hoch blockieren den Merge.

