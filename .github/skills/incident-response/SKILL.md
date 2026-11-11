---
name: incident-response
description: Unterstützt bei der Analyse und Behandlung von Sicherheitsvorfällen (kompromittierte Secrets/Konten, Fake-Review-Kampagnen, Audit-Manipulation, kritische CVEs, Datenschutzverletzungen) anhand der Runbooks aus docs/06-betriebskonzept.md.
---

# Skill: Incident Response

## Grundsätze

- **Beweise sichern vor Änderungen** (Logs exportieren, Audit-Kette prüfen, Zeitpunkte notieren).
- Destruktive Schritte (Secrets rotieren, Konten sperren, Container stoppen) **nur nach Bestätigung durch den Menschen**.
- Jede Maßnahme mit Zeitstempel protokollieren (Vorfallsdokumentation, Art. 33 Abs. 5 DSGVO).

## Phasen (NIST SP 800-61)

1. **Erkennen & Einstufen:** Quelle (SIEM-Use-Case UC1–UC8, Meldung), betroffene Komponenten, Schwere.
2. **Eindämmen:** siehe Runbooks.
3. **Beseitigen:** Ursache beheben, Images neu bauen, Tests/Scans.
4. **Wiederherstellen:** ggf. Restore, `GET /api/v1/admin/audit/verify` muss `intact: true` liefern.
5. **Nachbereiten:** Lessons Learned, Skill `threat-model-update`, Restrisiken aktualisieren.

## Runbooks

| Vorfall | Maßnahmen |
|---|---|
| `PSEUDONYM_KEY` kompromittiert | Neuen Schlüssel erzeugen; Migrationsjob zur Re-Pseudonymisierung (`orders.user_pseudonym`, `reviews.author_pseudonym`, `audit_log.actor`); DSFA neu bewerten; Meldepflicht prüfen |
| `SENTIMENT_TOKEN` kompromittiert | `python scripts/init_secrets.py --force` (lokal, betrifft **alle** Secrets – vorher Backup!) bzw. neue Key-Vault-Version; beide Dienste neu starten |
| Fake-Review-Kampagne | `FRAUD_THRESHOLD=0` temporär (alles in Moderation); Moderationsqueue nach `near_duplicate`/`burst` filtern; betroffene Accounts in Keycloak prüfen/deaktivieren |
| Konto-Übernahme (Admin/Moderator) | Benutzer in Keycloak deaktivieren, Sessions beenden, Admin-Events + Audit-Log der Pseudonym-Aktionen auswerten, Moderationsentscheidungen revidieren |
| Audit-Kette gebrochen | `first_broken_entry` ermitteln, DB-Zugriffe (PostgreSQL-Logs, Key-Vault-Logs) korrelieren, Backup-Vergleich |
| Kritische CVE | Skill `dependency-cve-check`; ohne Fix: Kompensation am Gateway, Funktion deaktivieren |
| Brute Force / Credential Stuffing | Keycloak-Sperren prüfen, Rate-Limit `auth` verschärfen, betroffene Konten zur Passwortänderung zwingen |

## Datenschutzverletzung (Art. 33/34)

- Bewertung des Risikos für Betroffene gemeinsam mit DSB.
- Meldung an Aufsichtsbehörde **innerhalb von 72 h** nach Kenntnis, sofern nicht voraussichtlich risikolos.
- Benachrichtigung Betroffener bei hohem Risiko.

## Nützliche Abfragen

```sql
-- Reviews eines Pseudonyms in Zeitraum
SELECT id, product_id, status, fraud_score, created_at FROM reviews
WHERE author_pseudonym = :p AND created_at BETWEEN :von AND :bis;

-- Moderationsentscheidungen eines Akteurs
SELECT ts, target, details FROM audit_log WHERE actor = :p AND action = 'review.moderate' ORDER BY ts;
```

