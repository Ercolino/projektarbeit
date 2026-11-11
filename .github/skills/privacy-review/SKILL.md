---
name: privacy-review
description: DSGVO-Prüfung bei Änderungen, die personenbezogene Daten betreffen (neue Felder, Zwecke, Empfänger, Logs, Analysen, Drittanbieter). Aktualisiert Verzeichnis von Verarbeitungstätigkeiten, DSFA, TOMs und Löschkonzept in docs/04-datenschutzkonzept.md.
---

# Skill: Datenschutz-Review (DSGVO)

## Auslöser

- Neues Datenbankfeld oder neue Tabelle mit Personenbezug (auch Pseudonyme!)
- Neue Logausgaben, Metriken, Analysen oder Exporte
- Neuer Empfänger (Cloud-Dienst, LLM-API, Monitoring-SaaS)
- Neue automatisierte Bewertung/Scoring von Nutzern
- Änderung von Aufbewahrungs- oder Löschlogik

## Prüffragen

1. **Datenminimierung (Art. 5 Abs. 1 c):** Ist das Datum wirklich nötig? Reicht Pseudonym, Aggregat oder Kürzung?
2. **Zweck & Rechtsgrundlage (Art. 6):** b) Vertrag, c) gesetzliche Pflicht, f) berechtigtes Interesse (Abwägung dokumentieren), a) Einwilligung.
3. **Speicherort:** Identitätsdaten nur in Keycloak; Shop-DB nur `pseudonymize()`-Werte.
4. **Empfänger/Drittland:** EU-Region? AVV (Art. 28)? Bei US-Anbietern DPF/SCC + TIA.
5. **Automatisierte Entscheidung (Art. 22):** Führt ein Score zu einer Entscheidung ohne Menschen? → Moderation statt Auto-Löschung.
6. **Löschung:** Frist festlegen, Umsetzung (`DELETE /me/data`, Job, Log-Retention) prüfen.
7. **Betroffenenrechte:** Ist das neue Datum in `GET /me/data` enthalten und von `DELETE /me/data` erfasst?
8. **DSFA-Schwelle:** Kriterienliste in §4.4 neu bewerten (≥ 2 Kriterien ⇒ DSFA aktualisieren).

## Zu aktualisierende Stellen

| Änderung | Datei / Abschnitt |
|---|---|
| Neue Verarbeitung | `docs/04-datenschutzkonzept.md` §4.2 (VVT-Zeile) |
| Berechtigtes Interesse | §4.3 Interessenabwägung |
| Neues Risiko | §4.4 Kurz-DSFA |
| Neue Schutzmaßnahme | §4.5 TOMs |
| Frist | §4.6 Löschkonzept |
| Export/Löschung | `services/shop-api/app/routers/privacy.py` + Test `test_gdpr_export_and_erase` |

## Code-Regeln

- Keine IP-Adressen, E-Mails, Namen, Subject-IDs speichern oder loggen.
- Freitext immer `redact_pii()`; Erkennungslücken (Namen, Adressen) als Restrisiko führen.
- Analysten-Endpunkte liefern nur Aggregate (keine Einzeldatensätze, keine Pseudonyme).

> Hinweis: Rechtliche Bewertungen sind als Entwurf zu kennzeichnen und mit Betreuung/DSB abzustimmen.

