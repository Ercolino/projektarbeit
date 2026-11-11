# Copilot-Anweisungen

Die verbindlichen Regeln für KI-Agenten stehen in [`AGENTS.md`](../AGENTS.md) im Repository-Root.
Wiederverwendbare Arbeitsabläufe liegen als Skills unter [`.github/skills/`](skills/).

Kurzfassung der wichtigsten Regeln:

- Sicherheit und Datenschutz haben Vorrang vor Funktionsumfang (Security by Design).
- Nach jeder Änderung beide Testsuites ausführen (Skill `run-tests`).
- Keine Secrets, keine personenbezogenen Daten in Code, Logs oder Testdaten.
- Jeder Endpunkt: Autorisierung, `StrictModel`-Validierung, Sanitizing, Audit (Skill `secure-api-endpoint`).
- Abhängigkeiten exakt pinnen und vorher auf CVEs prüfen (Skill `dependency-cve-check`).
- Doku in `docs/` synchron halten (Skill `docs-sync`).
- Antworten und Doku auf Deutsch.

