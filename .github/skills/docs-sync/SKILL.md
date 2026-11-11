---
name: docs-sync
description: Hält die Projektdokumentation in docs/ und README.adoc konsistent mit Code und Infrastruktur. Verwenden nach jeder Änderung an Sicherheit, Datenschutz, Endpunkten, Infrastruktur oder Tests.
---

# Skill: Dokumentation synchronisieren

## Zuordnung Änderung → Doku

| Änderung | Datei(en) |
|---|---|
| Neue Komponente / Datenfluss / Netz | `docs/01-architektur.md`, `docs/02-bedrohungsmodell.md` |
| Neuer/geänderter Endpunkt oder Rolle | `docs/03-sicherheitskonzept.md` §3.3 Rechtematrix |
| Krypto, TLS, Secrets | `docs/03-sicherheitskonzept.md` §3.4 |
| Personenbezogene Daten, Fristen, Empfänger | `docs/04-datenschutzkonzept.md` (Skill `privacy-review`) |
| Sentiment/LLM/Fraud | `docs/05-ki-sicherheit.md` |
| Logging, Backup, CI/CD, Alarme | `docs/06-betriebskonzept.md` |
| Neues/erledigtes Restrisiko | `docs/07-restrisiken-ausblick.md` |
| Neuer Test | `docs/08-testnachweis.md` (Anforderung, Bedrohungs-ID, Testname, Datei); Testanzahl aktualisieren |
| Befehle, Setup, Struktur | `README.adoc`, `AGENTS.md` |

## Konsistenzprüfung

1. Verweise auf Dateien/Funktionen existieren noch (`grep` nach Funktionsnamen).
2. Zahlen stimmen: Testanzahl (`pytest -q` Ausgabe), Anzahl STRIDE-Einträge = Summe in §2.5.
3. Konfigurationswerte (Limits, Fristen, Token-Lebensdauer) entsprechen dem Code (`nginx.conf`, `realm-shop.json`, `config.py`, Terraform).
4. Mermaid-Diagramme sind syntaktisch gültig (Knoten-IDs ohne Leer-/Sonderzeichen).
5. Querverweise zwischen den Dokumenten (`[02](02-bedrohungsmodell.md)`) funktionieren.

## Stil

- Deutsch, sachlich, Tabellen bevorzugen.
- Maßnahmen immer mit **Fundstelle im Code** (prüfbar).
- Rechtliche Aussagen als Einschätzung formulieren, Normen zitieren (z. B. „Art. 6 Abs. 1 lit. f DSGVO“).
- README ist AsciiDoc (`README.adoc`), `docs/` ist Markdown.

