---
name: threat-model-update
description: Aktualisiert das STRIDE-Bedrohungsmodell in docs/02-bedrohungsmodell.md, wenn neue Komponenten, Datenflüsse, Schnittstellen, Rollen oder Funktionen hinzukommen. Enthält Bewertungsschema und Tabellenformat.
---

# Skill: Bedrohungsmodell aktualisieren (STRIDE)

## Auslöser

Neue/geänderte Komponente, Datenfluss, Vertrauensgrenze, externe Abhängigkeit (z. B. LLM-API),
Rolle, öffentlicher Endpunkt, Speicherort personenbezogener Daten.

## Ablauf

1. **Architektur** in `docs/01-architektur.md` anpassen: Komponententabelle, Mermaid-DFD (Vertrauensgrenzen als `subgraph`), Datenflusstabelle (Nr., Daten, Schutz).
2. **Je neuem Element/Datenfluss** alle sechs STRIDE-Kategorien durchgehen:

   | Kategorie | Leitfrage |
   |---|---|
   | S Spoofing | Kann sich jemand als anderer Nutzer/Dienst ausgeben? |
   | T Tampering | Können Daten/Code/Modelle unbemerkt verändert werden? |
   | R Repudiation | Kann eine Aktion abgestritten werden (fehlt Audit)? |
   | I Information Disclosure | Können vertrauliche/personenbezogene Daten abfließen? |
   | D Denial of Service | Kann der Dienst überlastet/blockiert werden? |
   | E Elevation of Privilege | Kann jemand mehr Rechte erlangen als vorgesehen? |

3. **Bewerten:** W (1–3) × S (1–3); 1–2 gering, 3–4 mittel, 6–9 hoch. Restrisiko nach Maßnahmen.
4. **Eintrag** in passende Tabelle mit fortlaufender ID (z. B. `T7`):
   `| ID | Bedrohung | Element | W×S | Maßnahme | Umsetzung (Datei/Funktion) | Rest |`
5. **Zusammenfassung** (§2.5) neu zählen – Summe muss Anzahl aller Einträge ergeben.
6. Restrisiko „mittel“ oder höher ⇒ Eintrag in `docs/07-restrisiken-ausblick.md`.
7. Maßnahme implementiert ⇒ Test ergänzen und in `docs/08-testnachweis.md` verlinken.

## Hinweise

- Maßnahmen konkret und prüfbar formulieren („`extra="forbid"` in `ReviewIn`“), nicht „Eingaben validieren“.
- Für KI-Komponenten zusätzlich OWASP LLM Top 10 in `docs/05-ki-sicherheit.md` prüfen.
- Angreifermodell (§2.2) erweitern, wenn neue Akteure relevant werden (z. B. LLM-Anbieter).

