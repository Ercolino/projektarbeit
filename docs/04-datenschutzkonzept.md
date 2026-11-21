# 04 – Datenschutzkonzept

> Hinweis: Dieses Konzept ist Teil einer studentischen Projektarbeit und ersetzt keine Rechtsberatung.
> Für einen Echtbetrieb sind Datenschutzbeauftragte/r und ggf. Rechtsberatung einzubinden.

## 4.1 Verantwortlichkeiten

| Rolle | Wer (Annahme) |
|---|---|
| Verantwortlicher (Art. 4 Nr. 7) | Shop-Betreiber |
| Auftragsverarbeiter (Art. 28) | Cloud-Anbieter (Microsoft Azure, EU-Region); optional LLM-Anbieter |
| Datenschutzbeauftragte/r | zu benennen (§ 38 BDSG, falls Schwellen erreicht) |

## 4.2 Verzeichnis von Verarbeitungstätigkeiten (Art. 30) – Auszug

| Nr. | Verarbeitung | Zweck | Betroffene | Datenkategorien | Rechtsgrundlage | Empfänger | Löschfrist |
|---|---|---|---|---|---|---|---|
| V1 | Kundenkonto | Login, Kontoverwaltung | Kunden | E-Mail, Passwort-Hash, OTP-Secret, Login-Events | Art. 6 (1) b | IdP (intern), Hosting | Kontolöschung; Events 30 Tage |
| V2 | Bestellung | Vertragserfüllung | Kunden | Pseudonym, Produkt, Zeitpunkt | Art. 6 (1) b, c | Hosting | gesetzliche Aufbewahrung (s. 4.6) |
| V3 | Bewertungen veröffentlichen | Kaufentscheidungshilfe | Bewertende | Pseudonym, Sterne, Titel, Text (PII geschwärzt) | Art. 6 (1) a (freiwillige Abgabe) bzw. f | Öffentlichkeit (ohne Pseudonym) | bis Widerruf/Löschung |
| V4 | Sentiment-Analyse | Aggregierte Produktauswertung | Bewertende | Bereinigter Text (ohne Personenbezug), Label, Score | Art. 6 (1) f | Analysten (nur Aggregate) | mit Review |
| V5 | Fake-Review-Erkennung | Schutz vor Manipulation (§ 5b UWG, Art. 6 (1) f) | Bewertende | Pseudonym, Zeitmuster, Textähnlichkeit, Fraud-Score | Art. 6 (1) f | Moderatoren | mit Review |
| V6 | Sicherheits-/Audit-Logs | IT-Sicherheit, Nachweis | alle Nutzer | Pseudonym, Aktion, Zeit; gekürzte IP | Art. 6 (1) f, Art. 32 | Admins | Zugriffslogs 90 Tage; Audit-Log 1 Jahr |

## 4.3 Interessenabwägung (Art. 6 Abs. 1 lit. f) für V4/V5

- **Berechtigtes Interesse:** Echtheit der Bewertungen (gesetzliche Pflicht zur Information über
  Prüfmaßnahmen, § 5b Abs. 3 UWG), Produktverbesserung.
- **Erforderlichkeit:** Ohne Mustererkennung ist Manipulation nicht wirksam erkennbar; Sentiment
  erfolgt auf bereinigtem Text, Analysten sehen nur Aggregate.
- **Interessen der Betroffenen:** Keine Profilbildung über Produktgrenzen hinaus, keine Werbung,
  keine automatische Löschung (Art. 22) – verdächtige Reviews werden **von Menschen** geprüft.
- **Ergebnis:** Interessen des Verantwortlichen überwiegen bei Umsetzung der TOMs.

## 4.4 Datenschutz-Folgenabschätzung (Art. 35) – Schwellwertanalyse

| Kriterium (DSK-Liste / EDSA WP248) | erfüllt? | Begründung |
|---|---|---|
| Bewertung/Scoring | **teilweise** | Fraud-Score über Nutzerverhalten |
| Automatisierte Entscheidung mit Rechtswirkung | nein | nur Weiterleitung an menschliche Moderation |
| Systematische Überwachung | nein | – |
| Sensible Daten (Art. 9) | nein (möglich im Freitext) | PII-Schwärzung, Moderation |
| Umfangreiche Verarbeitung | abhängig vom Shop | – |
| Datenabgleich/Zusammenführung | nein | – |
| Neue Technologien (KI) | **ja** | ML/LLM-Klassifikation |

**Ergebnis:** 2 Kriterien (teilweise) erfüllt → **DSFA wird durchgeführt** (Empfehlung EDSA ab 2 Kriterien).

### Kurz-DSFA

| Risiko für Betroffene | Eintritt | Schwere | Maßnahmen | Rest |
|---|---|---|---|---|
| Re-Identifikation bei Datenleck | mittel | mittel | Pseudonymisierung mit Schlüssel im Key Vault, Trennung IdP/Shop-DB | gering |
| Fehlklassifikation → Review unterdrückt | mittel | gering | Keine Löschung, nur Moderation; Begründung im Audit | gering |
| Offenlegung personenbezogener Daten Dritter im Text | mittel | mittel | Automatische Schwärzung + Moderation | gering–mittel |
| Übermittlung an LLM-Anbieter | gering (optional) | mittel | Standard lokal; sonst AVV, EU-Region, nur bereinigte Texte, kein Training mit Kundendaten (vertraglich) | gering |
| Diskriminierung durch Modell (Sprache, Dialekt) | gering | gering | Kein Ausschluss, menschliche Prüfung, Stichproben-Evaluation | gering |

## 4.5 Technische und organisatorische Maßnahmen (Art. 32)

| Schutzziel | Maßnahme | Umsetzung |
|---|---|---|
| Pseudonymisierung | HMAC-SHA-256 der IdP-ID | `privacy.pseudonymize()` |
| Verschlüsselung | TLS extern/DB, Verschlüsselung ruhender Daten (Cloud) | `nginx.conf`, Terraform |
| Vertraulichkeit | RBAC, MFA, Netzsegmentierung, Analysten nur Aggregate | `security.py`, Compose, `backoffice.py` |
| Integrität | Schema-Validierung, Audit-Hash-Kette | `schemas.py`, `audit.py` |
| Verfügbarkeit | Rate-Limits, Healthchecks, Autoscaling, Backups | [06](06-betriebskonzept.md) |
| Belastbarkeit | Fail-safe-Verhalten, Ressourcenlimits | `sentiment_client.py`, Compose |
| Wiederherstellbarkeit | Backups 14 Tage, Restore-Test | [06](06-betriebskonzept.md) |
| Überprüfung | CI-Security-Scans, Tests, jährliches Review des Konzepts | `.github/workflows` |
| Datenminimierung | Keine Namen/E-Mails/IP in Shop-DB, IP-Kürzung in Logs, PII-Schwärzung | Datenmodell, `nginx.conf` |
| Datenschutzfreundliche Voreinstellungen (Art. 25) | Öffentliche Reviews ohne Pseudonym; Sentiment lokal | `ReviewPublic`, Compose |

## 4.6 Löschkonzept

| Datenart | Speicherort | Frist | Auslöser | Umsetzung |
|---|---|---|---|---|
| Bewertungen | Shop-DB | bis Löschwunsch / Kontolöschung | `DELETE /me/data` | implementiert |
| Bestellungen | Shop-DB | 6 Jahre (Handelsbriefe, § 257 HGB) bzw. 8 Jahre (Buchungsbelege, § 147 AO i. d. F. ab 2025) | Fristablauf | Lösch-Job `app/retention.py` (täglich), Standard 2922 Tage, Untergrenze 2190 Tage im Code und in Terraform erzwungen |
| Kontodaten | Keycloak | bis Kontolöschung | Nutzer / Support | Keycloak-Funktion |
| Login-Events | Keycloak | 30 Tage | automatisch | `eventsExpiration` |
| Zugriffslogs | Gateway/Log Analytics | 90 Tage | automatisch | `log_retention_days`, Log-Rotation |
| Audit-Log | Shop-DB | 1 Jahr, danach Löschung | Fristablauf | Lösch-Job `app/retention.py`; gelöschtes Segment wird als `AuditAnchor` (letzter Hash + SHA-256-Prüfsumme) festgehalten, die Kette bleibt prüfbar. Bei gebrochener Kette wird nicht gelöscht |
| Backups | Azure | 14 Tage | automatisch | Terraform |

Begründung Audit-Log nach Löschung: Pseudonym und Aktion bleiben bis Fristablauf zur Nachweisführung
(Art. 5 Abs. 2, Art. 17 Abs. 3 lit. e) erhalten; der Text der Bewertung wird **nicht** im Audit-Log gespeichert.

## 4.7 Betroffenenrechte

| Recht | Umsetzung |
|---|---|
| Auskunft (Art. 15) / Datenübertragbarkeit (Art. 20) | `GET /api/v1/me/data` (JSON, maschinenlesbar); Stammdaten über Keycloak-Account-Konsole |
| Berichtigung (Art. 16) | Kontodaten in Keycloak; Reviews: löschen und neu verfassen (Ausbaustufe: Bearbeiten) |
| Löschung (Art. 17) | `DELETE /api/v1/me/data`; Kontolöschung in Keycloak |
| Widerspruch (Art. 21) | Löschung der Bewertung; Analyse erfolgt nur auf Reviews |
| Keine automatisierte Entscheidung (Art. 22) | Fraud-Score führt nur zur menschlichen Prüfung |

## 4.8 Transparenz und Einwilligung

- Datenschutzerklärung: Hinweis auf Sentiment-Analyse, Fake-Review-Erkennung, Prüfung durch Moderation.
- § 5b Abs. 3 UWG: Information, **dass und wie** die Echtheit geprüft wird (nur verifizierte Käufer).
- TDDDG: Keine Tracking-Cookies; Keycloak-Session-Cookies sind technisch notwendig (§ 25 Abs. 2 Nr. 2).

## 4.9 Drittlandtransfer

Standard: kein Drittlandtransfer (EU-Region per Terraform-Validierung erzwungen, lokale Modelle).
Bei Nutzung eines US-Anbieters (auch mit EU-Rechenzentrum): Prüfung EU-US Data Privacy Framework,
AVV, Standardvertragsklauseln, Transfer Impact Assessment.

