# 05 – KI-Sicherheit & Fake-Review-Erkennung

## 5.1 Optionen für die Sentiment-Analyse

Implementiert in `services/sentiment-service/app/backends.py`, umschaltbar über `SENTIMENT_BACKEND`.

| Kriterium | I: Lexikon (`lexicon`) | II: BERT lokal (`transformers`) | III: LLM self-hosted (`llm`) | IV: LLM-API extern (`llm`) |
|---|---|---|---|---|
| Qualität | gering | gut (Deutsch) | sehr gut | sehr gut |
| Datenabfluss | keiner | keiner | keiner | **an Anbieter** |
| Prompt Injection | – | – | möglich | möglich |
| Supply-Chain-Risiko | sehr gering | Modell + Bibliotheken | Modell + Runtime | Anbieter |
| Ressourcen | minimal | CPU/RAM ~2 GB | GPU empfohlen | keine, aber Kosten |
| DSGVO-Aufwand | gering | gering | gering | AVV, Transfer-Prüfung |
| **Empfehlung** | Demo/Fallback | **Standard** | Forschung/Vergleich | nur mit Auflagen |

## 5.2 Bedrohungen nach OWASP Top 10 for LLM Applications (2025)

| ID | Risiko | Relevanz | Maßnahme | Code |
|---|---|---|---|---|
| LLM01 | Prompt Injection | Review-Text ist nicht vertrauenswürdige Eingabe | System-Prompt markiert Text als Daten, Delimiter `<review>` werden aus Eingabe entfernt, keine Tools | `LLMBackend` |
| LLM02 | Sensitive Information Disclosure | Text könnte PII enthalten | PII-Schwärzung **vor** Übermittlung | `redact_pii()` |
| LLM03 | Supply Chain | Manipulierte Modelle (Pickle-RCE, Remote-Code) | Revision per Commit-SHA gepinnt (`MODEL_REVISION` Pflicht), `use_safetensors=True`, `trust_remote_code=False`, Bibliotheken ohne bekannte CVEs | `TransformersBackend` |
| LLM04 | Data & Model Poisoning | Gezielte Fake-Reviews verfälschen Trainingsdaten | Training nur mit moderierten (`published`) Reviews, Ausschluss von Reviews mit Fraud-Score > 0, versionierte Datensätze | Prozess (5.4) |
| LLM05 | Improper Output Handling | LLM liefert beliebigen Text | Strikte JSON-Ausgabe, Allow-List der Labels, Score-Bereich – **doppelt** geprüft (Service und Shop-API) | `LLMBackend`, `sentiment_client.py` |
| LLM06 | Excessive Agency | LLM könnte Aktionen auslösen | Keine Tools/Function Calls, Ergebnis nur ein Label | `LLMBackend` |
| LLM07 | System Prompt Leakage | System-Prompt enthält keine Geheimnisse | keine Secrets im Prompt | – |
| LLM10 | Unbounded Consumption | Kosten/DoS | `max_tokens=30`, Text ≤ 2000 Zeichen, Timeout, Rate-Limit am Gateway | `LLMBackend`, `nginx.conf` |

**Nachweis:** `test_llm_prompt_injection_output_is_rejected` simuliert ein durch Injection
„gekapertes“ Modell; die Ausgabe wird verworfen und mit niedriger Konfidenz auf das Lexikon zurückgefallen.

## 5.3 Fake-Review-Erkennung (Pattern-Analyse)

Implementiert in `services/shop-api/app/fraud.py`. Die Heuristik ist bewusst **erklärbar**
(jede Erhöhung des Scores hat einen lesbaren Grund), damit Moderatoren nachvollziehbar entscheiden.

| Signal | Muster | Gewicht |
|---|---|---|
| `burst` | ≥ `MAX_REVIEWS_PER_DAY` Reviews in 24 h vom selben Account | 0,4 |
| `near_duplicate` | Jaccard-Ähnlichkeit (Wort-3-Gramme) ≥ 0,7 zu einem der letzten 200 Reviews des Produkts | 0,5 |
| `rating_sentiment_mismatch` | 4–5 Sterne + negatives Sentiment oder 1–2 Sterne + positives Sentiment | 0,25 |
| `review_immediately_after_order` | Review < 2 min nach Kauf | 0,2 |
| `excessive_caps` | > 60 % Großbuchstaben | 0,1 |
| `repeated_characters` | `!!!!`, `sooooo` | 0,1 |
| `short_extreme_review` | < 5 Wörter und 1 oder 5 Sterne | 0,1 |

**Entscheidungslogik** (`reviews.py`):

```
veröffentlichen  ⇔  Sentiment verfügbar  ∧  Fraud-Score < FRAUD_THRESHOLD (0,5)
sonst            →  Status "pending" → Moderationswarteschlange (sortiert nach Score)
```

**Präventive Kontrollen** (vor der Heuristik):
nur verifizierte Käufer · ein Review je Produkt und Person (DB-Constraint) · Login erforderlich ·
Rate-Limit für Schreibzugriffe (10/min je IP).

### Grenzen und Weiterentwicklung

- Koordinierte Kampagnen mit unterschiedlichen Formulierungen werden nur teilweise erkannt
  → Ausbaustufe: Embedding-Ähnlichkeit, Graph-Analyse (gleiche Kaufzeitpunkte, Geräte-Fingerprints
  unter Beachtung des Datenschutzes).
- Gewichte sind heuristisch → Kalibrierung mit gelabelten Moderationsentscheidungen
  (Precision/Recall-Messung), ggf. überwachtes Modell (z. B. Gradient Boosting) mit denselben erklärbaren Features.

## 5.4 Sicherer ML-Lebenszyklus

| Phase | Maßnahme |
|---|---|
| Datenbeschaffung | Nur `published`-Reviews, PII-geschwärzt, Pseudonyme entfernt; Herkunft und Stand dokumentiert |
| Training | Isolierte Umgebung ohne Produktionszugriff; Datensatz-Hash festhalten |
| Evaluation | Testdatensatz mit manipulierten Beispielen (Adversarial Set), Fairness-Stichproben (Dialekte, Fremdsprachen) |
| Freigabe | Modellartefakt (safetensors) mit Hash/Signatur in Registry; Vier-Augen-Freigabe |
| Betrieb | Gepinnte Revision, Monitoring der Label-Verteilung (Drift / Poisoning-Indikator) |
| Außerbetriebnahme | Alte Modelle und Trainingsdaten gemäß Löschkonzept entfernen |

## 5.5 EU AI Act – Einordnung

Sentiment-Analyse von Produktbewertungen und Fake-Review-Erkennung fallen nach derzeitiger
Einschätzung **nicht** unter die Hochrisiko-Kategorien (Anhang III). Relevante Pflichten:
KI-Kompetenz der Beschäftigten (Art. 4); bei Einsatz eines Allzweck-LLM die Informationen des
Anbieters (Art. 53) berücksichtigen.

