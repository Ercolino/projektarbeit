# Projektdokumentation – IT-Sicherheit & Datenschutz

**Thema:** Produktbewertung-Patterns und Sentiment-Analyse für einen Online-Shop
**Schwerpunkt dieses Teils:** Security by Design, Datenschutz, Betriebssicherheit

| Nr. | Dokument | Inhalt |
|---|---|---|
| 01 | [Architektur](01-architektur.md) | Komponenten, Datenflüsse, Vertrauensgrenzen, Architekturentscheidungen |
| 02 | [Bedrohungsmodell](02-bedrohungsmodell.md) | STRIDE-Analyse, Risikobewertung, Maßnahmen-Mapping |
| 03 | [Sicherheitskonzept](03-sicherheitskonzept.md) | Authentifizierung, Autorisierung, Kryptographie, App- & Netzsicherheit |
| 04 | [Datenschutzkonzept](04-datenschutzkonzept.md) | VVT, Rechtsgrundlagen, DSFA, TOMs, Löschkonzept, Betroffenenrechte |
| 05 | [KI-Sicherheit](05-ki-sicherheit.md) | Sentiment-Optionen, Data Poisoning, Prompt Injection, Fake-Review-Erkennung |
| 06 | [Betriebskonzept](06-betriebskonzept.md) | Logging/Monitoring, Backup, Patch-Management, CI/CD, Incident Response |
| 07 | [Restrisiken & Ausblick](07-restrisiken-ausblick.md) | Offene Punkte, Restrisiko-Akzeptanz, nächste Schritte |
| 08 | [Testnachweis](08-testnachweis.md) | Zuordnung Sicherheitsanforderung → automatisierter Test |

## Methodik

1. **Architektur modellieren** (Datenflussdiagramm mit Vertrauensgrenzen)
2. **Bedrohungen identifizieren** mit STRIDE je Element/Datenfluss
3. **Risiken bewerten** (Eintrittswahrscheinlichkeit × Schadenshöhe, 3-stufig)
4. **Maßnahmen ableiten** und im Prototyp umsetzen
5. **Wirksamkeit nachweisen** durch automatisierte Tests und CI-Scans
6. **Restrisiken** dokumentieren

## Referenzen

- OWASP Top 10 (2021), OWASP API Security Top 10 (2023), OWASP Top 10 for LLM Applications (2025)
- BSI IT-Grundschutz-Kompendium (u. a. APP.3.1, APP.4.3, CON.1, CON.2, OPS.1.1.3, OPS.1.2.5, DER.1, SYS.1.6)
- BSI TR-02102 (Kryptographische Verfahren)
- DSGVO (insb. Art. 5, 6, 15–22, 25, 28, 30, 32, 35), TDDDG
- NIST SP 800-63B (Authentifizierung), RFC 9700 (OAuth 2.0 Security BCP)

