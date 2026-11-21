# 06 – Betriebskonzept

## 6.1 Logging & Monitoring

| Quelle | Inhalt | Format | Ziel (Cloud) | Aufbewahrung |
|---|---|---|---|---|
| Gateway | Zugriffe: Zeit, gekürzte IP, Methode, Pfad (ohne Query), Status, Request-ID | JSON | Log Analytics | 90 Tage |
| Shop-API | Anwendungsfehler (ohne Payload/PII) | JSON | Log Analytics | 90 Tage |
| Shop-API Audit-Log | Fachliche Aktionen (Review, Moderation, Export, Löschung) mit Hash-Kette | DB-Tabelle | DB + Export SIEM | 1 Jahr |
| Keycloak | Login, Fehlversuche, MFA-Änderungen, Admin-Events | Events | Log Analytics | 30 Tage (Events) |
| Key Vault | Jeder Secret-Zugriff | Azure Audit | Log Analytics | 90 Tage |
| PostgreSQL | Verbindungen, Checkpoints, Fehler | Server-Logs | Log Analytics | 90 Tage |

**Grundsätze:** keine Tokens, Passwörter oder Bewertungstexte in Logs; Korrelation über `X-Request-ID`;
Zeitsynchronisation über Plattform-NTP.

### Alarmierung (Use Cases für SIEM, z. B. Microsoft Sentinel / Wazuh)

| Use Case | Erkennung | Schwelle (Startwert) | Reaktion |
|---|---|---|---|
| UC1 Brute Force | Keycloak `LOGIN_ERROR` je Benutzer/IP | > 20 in 5 min | IP sperren, Konto prüfen |
| UC2 Rate-Limit-Überschreitung | Gateway Status 429 | > 500 in 5 min | DDoS-Prüfung, WAF-Regel |
| UC3 Review-Kampagne | Anteil `pending` mit `near_duplicate` je Produkt | > 5 in 1 h | Produkt beobachten, Moderation priorisieren |
| UC4 Audit-Kette gebrochen | `GET /admin/audit/verify` → `intact=false` (täglicher Job) | 1 | Sicherheitsvorfall (6.6) |
| UC5 Ungewöhnlicher Secret-Zugriff | Key-Vault-Zugriff durch andere Identität als App-Identity | 1 | Sicherheitsvorfall |
| UC6 Sentiment-Ausfall | Anteil `sentiment_unavailable` | > 10 % in 15 min | Dienst prüfen |
| UC7 Label-Drift | Verteilung positiv/negativ weicht > 20 % vom 30-Tage-Mittel ab | täglich | Poisoning/Modellfehler prüfen |
| UC8 Fehlerrate | HTTP 5xx | > 2 % in 5 min | Bereitschaft |
| UC9 Lösch-Job fehlgeschlagen | Ausführung `job-retention` mit Exit-Code ≠ 0 (Log `shop-api.retention`, Level `ERROR`) | 1 | Bei „Hash-Kette gebrochen“: Sicherheitsvorfall (6.6), sonst Job prüfen und neu starten |

**Lösch-Job:** `python -m app.retention` läuft täglich (Cloud: `azurerm_container_app_job.retention`,
Cron `retention_cron`; lokal: `docker compose --profile jobs run --rm retention`). `--dry-run` zählt nur.
Der Job prüft zuerst die Audit-Kette und löscht bei einem Bruch nichts (Beweissicherung).
Exit-Codes: `0` OK, `1` Kette gebrochen, `2` Konfigurationsfehler.

## 6.2 Datensicherung und Wiederherstellung

| Objekt | Verfahren | Häufigkeit | Aufbewahrung | RPO | RTO |
|---|---|---|---|---|---|
| Shop-DB (Cloud) | Azure PITR-Backup | kontinuierlich | 14 Tage | ≤ 5 min | 4 h |
| Keycloak-DB (Cloud) | Azure PITR-Backup | kontinuierlich | 14 Tage | ≤ 5 min | 4 h |
| Lokale DBs | `pg_dump` verschlüsselt (z. B. `age`) auf separates Ziel | täglich | 14 Tage | 24 h | 8 h |
| Infrastruktur | Terraform-Code (Git) + Remote-State (versioniert) | bei Änderung | unbegrenzt | – | 2 h |
| Secrets | Key Vault Soft Delete + Purge Protection | – | 30 Tage | – | – |
| Container-Images | Registry, unveränderliche Tags (Commit-SHA) | je Build | 90 Tage | – | – |

**Restore-Test:** quartalsweise Wiederherstellung in eine Testumgebung inkl. Prüfung der Audit-Kette
(`intact=true`). Ergebnis protokollieren.

**Hinweis Datenschutz:** Gelöschte Reviews bleiben bis zu 14 Tage in Backups; dies ist in der
Datenschutzerklärung zu erwähnen. Bei einem Restore werden bekannte Löschungen erneut angewendet.

## 6.3 Patch- und Schwachstellenmanagement

| Ebene | Werkzeug | Rhythmus | Frist kritisch/hoch |
|---|---|---|---|
| Python-Abhängigkeiten | Dependabot, pip-audit (CI) | wöchentlich + jeder Build | 72 h / 14 Tage |
| Container-Basis-Images | Dependabot (docker), Trivy | wöchentlich + jeder Build | 72 h / 14 Tage |
| Keycloak, PostgreSQL, nginx | Versions-Pin, Release Notes beobachten | monatlich | 72 h / 14 Tage |
| Azure-Plattform | vom Anbieter verwaltet (PaaS) | – | – |
| Terraform-Provider | Dependabot (terraform) | wöchentlich | 14 Tage |

## 6.4 Sichere Software-Lieferkette (CI/CD)

Pipeline `.github/workflows/ci-security.yml`:

```mermaid
flowchart LR
    C[Commit / PR] --> T[Tests]
    C --> SAST[SAST<br/>Bandit, Semgrep]
    C --> SCA[SCA<br/>pip-audit]
    C --> SEC[Secret-Scan<br/>gitleaks]
    C --> IAC[IaC/Config<br/>Trivy, Hadolint]
    C --> TF[Terraform<br/>fmt, validate]
    T & SAST & SCA & SEC & IAC & TF --> B[Image-Build]
    B --> SCAN[Image-Scan<br/>Trivy HIGH/CRITICAL]
    SCAN --> SBOM[SBOM<br/>CycloneDX]
    SBOM -.Ausbaustufe.-> SIGN[Signatur cosign] -.-> DEP[Deploy]
```

Regeln: Merge nur bei grüner Pipeline und Review (Branch Protection); `GITHUB_TOKEN` nur `contents: read`;
kein `latest`-Tag (Terraform-Validierung); Deployments ausschließlich über Terraform.

## 6.5 Zugangs- und Berechtigungsmanagement (Betrieb)

| Zugang | Wer | Absicherung |
|---|---|---|
| Azure-Subscription | Betriebsteam | Entra ID + MFA, Rollen nur über PIM (zeitlich begrenzt) |
| Key Vault Secrets Officer | Deployment-Identität | nur während Deployment, Admin-IP-Beschränkung |
| Keycloak-Admin | 1–2 Admins | lokal nur 127.0.0.1; MFA im Master-Realm einrichten |
| Datenbank | niemand direkt | kein öffentlicher Endpunkt; Notfallzugriff über Bastion/Jumphost mit Protokollierung |
| Moderation / Analyse | Fachbereich | Keycloak-Rollen, MFA für Moderation |

Rezertifizierung der Rollen: halbjährlich.

## 6.6 Incident Response

Angelehnt an NIST SP 800-61 / BSI DER.2.1.

| Phase | Maßnahmen |
|---|---|
| 1. Vorbereitung | Kontaktliste, Runbooks (unten), Log-Zugriff, Übung 1×/Jahr |
| 2. Erkennung & Analyse | SIEM-Alarm (6.1), Meldung durch Nutzer; Klassifikation (niedrig/mittel/hoch/kritisch) |
| 3. Eindämmung | Betroffene Tokens/Sessions widerrufen (Keycloak), Secrets rotieren, Netzregeln verschärfen, Container isolieren |
| 4. Beseitigung | Ursache beheben (Patch, Konfiguration), Images neu bauen |
| 5. Wiederherstellung | Restore aus Backup, Audit-Kette prüfen, verstärktes Monitoring |
| 6. Nachbereitung | Lessons Learned, Bedrohungsmodell aktualisieren |

**Datenschutzverletzung:** Bewertung durch DSB; Meldung an die Aufsichtsbehörde **binnen 72 h**
(Art. 33), Benachrichtigung Betroffener bei hohem Risiko (Art. 34). Dokumentation jedes Vorfalls (Art. 33 Abs. 5).

### Runbooks (Kurzform)

| Szenario | Sofortmaßnahmen |
|---|---|
| Pseudonymisierungsschlüssel kompromittiert | Schlüssel rotieren + Re-Pseudonymisierung, DSFA neu bewerten, Meldung prüfen |
| Sentiment-Token kompromittiert | Token im Key Vault/Secret neu setzen, beide Dienste neu starten |
| Fake-Review-Kampagne | Produkt temporär auf „alle Reviews moderieren“ (Schwelle 0), Accounts prüfen, ggf. sperren |
| IdP-Admin kompromittiert | Admin deaktivieren, alle Sessions beenden, Realm-Signaturschlüssel rotieren, Admin-Events auswerten |
| Kritische CVE in Abhängigkeit | Version anheben, Pipeline, Deploy; bei fehlendem Fix: Workaround/WAF-Regel |

## 6.7 Notfall- und Kontinuitätsplanung

- Ausfall Sentiment: Shop läuft weiter, neue Reviews landen in Moderation (fail-safe, getestet).
- Ausfall IdP: Lesen weiter möglich, Schreiben/Login nicht → Wiederanlauf aus Backup, Ziel 4 h.
- Ausfall Region: Ausbaustufe Geo-redundante Backups (`geo_redundant_backup_enabled`) und zweite Region.

