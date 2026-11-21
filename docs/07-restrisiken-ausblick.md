# 07 – Restrisiken & Ausblick

## 7.1 Restrisiken

| ID | Restrisiko | Bezug | Bewertung | Behandlung | Maßnahme / Begründung |
|---|---|---|---|---|---|
| RR1 | Keycloak-Admin-Konsole in der Cloud öffentlich erreichbar | E5 | mittel | **reduzieren** | Azure Front Door + WAF mit Regel für `/auth/admin`, alternativ eigener interner Admin-Hostname |
| RR2 | Apps nutzen in der Cloud den DB-Administrator | E4 | mittel | **reduzieren** | Eigene DB-Rollen (`shop_app`, `keycloak_app`) mit minimalen Rechten, Entra-ID-Auth mit Managed Identity |
| RR3 | Raffinierte Review-Kampagnen (umformuliert, verteilte Accounts) | T1 | mittel | reduzieren / akzeptieren | Embedding-Ähnlichkeit, Graph-Analyse; Rest durch Moderation akzeptiert |
| RR4 | Namen/Adressen im Freitext werden nicht geschwärzt | I2 | mittel | reduzieren | NER-Modell (z. B. spaCy `de_core_news`) ergänzen; bis dahin Moderation + Meldefunktion |
| RR5 | Verteilte DDoS-Angriffe | D1 | mittel | übertragen | CDN/WAF des Cloud-Anbieters (Front Door, DDoS Protection) |
| RR6 | Supply-Chain trotz Scans (Zero-Day, kompromittierter Maintainer) | T6 | mittel | reduzieren | Image-Signatur (cosign), Hash-Pinning (`pip --require-hashes`), privater Paket-Mirror |
| RR7 | Data Poisoning bei späterem eigenem Training | T4 | mittel | reduzieren | Prozess 5.4 umsetzen, Drift-Monitoring UC7 |
| RR8 | Externer LLM-Anbieter (Option IV) | I7 | mittel | vermeiden (Standard) | Nur nach DSFA-Update, AVV, EU-Region |
| RR9 | Rotation des Pseudonymisierungsschlüssels aufwendig | – | gering | akzeptieren | Migrationsjob dokumentieren; Rotation nur anlassbezogen |
| RR10 | Audit-Log liegt in derselben DB wie Fachdaten | T5 | gering | reduzieren | Täglicher Export des letzten Hashes in WORM-Speicher (Immutable Blob) |
| RR11 | Service-Token statt mTLS zwischen Diensten | S4 | gering | akzeptieren (Prototyp) | Netzsegmentierung kompensiert; Ausbau mit Service Mesh |
| RR12 | MFA-Nachweis im Token erfordert manuelle Keycloak-Konfiguration | S3 | gering | reduzieren | Authentication-Flow in Realm-Export aufnehmen |
| RR13 | ~~Lösch-Jobs (Bestellungen, Audit-Log) nicht implementiert~~ **umgesetzt** – Rest: Fristbeginn ab Bestelldatum statt Ende des Kalenderjahres (§ 257 Abs. 5 HGB) | DSGVO | gering | reduzieren | `app/retention.py`, Compose-Profil `jobs`, `azurerm_container_app_job.retention`; Fristen mit Puffer gewählt, Feinabstimmung mit Steuerberatung |
| RR14 | Demo-Benutzer im Realm-Export | S2 | gering (lokal) | vermeiden | Vor Cloud-Betrieb entfernen (Checkliste) |

**Restrisiko-Akzeptanz:** Für den Prototyp werden RR9, RR11 sowie die Rest-Anteile von RR3
akzeptiert. Alle als „reduzieren“ markierten Risiken sind **vor** einem Echtbetrieb umzusetzen.

## 7.2 Go-Live-Checkliste (Auszug)

- [ ] Demo-Benutzer aus `realm-shop.json` entfernt, Redirect-URIs auf echte Domain gesetzt
- [ ] OTP-Authentication-Reference (`otp`) im Browser-Flow konfiguriert, MFA für Master-Realm-Admins
- [ ] WAF vor Shop-API und Keycloak, `/auth/admin` gesperrt
- [ ] Eigene DB-Rollen, `pgadmin` nur für Notfälle
- [ ] Lösch-Job geplant (Cron bzw. `job-retention`) und Fehlschlag-Alarm aktiv, Datenschutzerklärung veröffentlicht (inkl. § 5b UWG-Hinweis)
- [ ] SIEM-Use-Cases UC1–UC9 aktiv, Alarmierung getestet
- [ ] Restore-Test erfolgreich, Incident-Response-Kontakte gepflegt
- [ ] Penetrationstest (extern) ohne offene kritische/hohe Befunde
- [ ] Image-Signaturen und Hash-Pinning aktiv

## 7.3 Ausblick / mögliche Erweiterungen der Projektarbeit

1. **Penetrationstest** des Prototyps (OWASP ZAP Baseline/Full Scan in CI, manuelle Tests nach OWASP WSTG)
2. **Evaluation der Fake-Review-Erkennung** mit synthetischen Kampagnen (Precision/Recall, ROC)
3. **Vergleich der Sentiment-Backends** (Genauigkeit, Latenz, Kosten, Angriffsfläche)
4. **Kubernetes-Variante** mit Network Policies, Pod Security Standards (`restricted`), Service Mesh (mTLS)
5. **Policy as Code** (z. B. OPA/Conftest, Checkov) für Terraform

