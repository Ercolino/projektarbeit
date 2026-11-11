---
name: sentiment-backend
description: Einbinden, Wechseln oder Härten eines Sentiment-Backends (Lexikon, lokales BERT-Modell, selbst gehostetes oder externes LLM) im sentiment-service, inklusive Supply-Chain- und Prompt-Injection-Schutz.
---

# Skill: Sentiment-Backend

## Schnittstelle

`services/sentiment-service/app/backends.py`:

```python
class Backend(Protocol):
    name: str
    def predict(self, text: str) -> Result: ...   # Result(label ∈ LABELS, score ∈ [0,1])
```

Auswahl über `SENTIMENT_BACKEND` in `load_backend()`; Konfiguration nur über Umgebungsvariablen.

## Backend wechseln

| Ziel | Schritte |
|---|---|
| `lexicon` | Standard, keine weiteren Variablen |
| `transformers` | Build-Arg `REQUIREMENTS=requirements-ml.txt`; `MODEL_NAME`, **`MODEL_REVISION` (Commit-SHA, Pflicht)**; Modell ins Image vorladen, da das Netz `ml` keinen Internetzugang hat |
| `llm` (self-hosted) | `LLM_BASE_URL` (OpenAI-kompatibel, z. B. Ollama/vLLM im Netz `ml`), `LLM_MODEL` |
| `llm` (extern) | Zusätzlich `LLM_API_KEY` als Secret; **vorher** Skill `privacy-review` (AVV, EU-Region, DSFA) und Netzfreigabe nur zum Anbieter-Endpunkt |

## Neues Backend implementieren

1. Klasse mit `name` und `predict()`; schwere Importe lazy im `__init__`.
2. Ausgabe auf `LABELS` normalisieren; unbekannt ⇒ `neutral` oder Fallback.
3. Fehler abfangen ⇒ Fallback auf `LexiconBackend` mit Score ≤ 0,5 (signalisiert geringe Konfidenz).
4. In `load_backend()` registrieren.
5. Tests mit gemocktem Modell/HTTP in `tests/test_sentiment.py`.

## Pflicht-Härtung

| Risiko | Maßnahme |
|---|---|
| Modell-Supply-Chain (LLM03) | `trust_remote_code=False`, `use_safetensors=True`, gepinnte Revision, CVE-freie `transformers`/`torch` |
| Prompt Injection (LLM01) | Text nur als Daten zwischen Delimitern, Delimiter aus Eingabe entfernen, keine Tools/Function Calls |
| Output Handling (LLM05) | Striktes JSON, Allow-List-Label, Score-Bereich; Shop-API prüft zusätzlich (`sentiment_client.py`) |
| Datenabfluss (LLM02) | Nur PII-bereinigter Text (erfolgt in shop-api vor dem Aufruf) |
| Kosten/DoS (LLM10) | `max_tokens` klein, Text ≤ 2000 Zeichen, Timeout |
| Logging | Keine Review-Texte loggen |

## Doku

Optionstabelle und OWASP-LLM-Mapping in `docs/05-ki-sicherheit.md`; bei externem LLM VVT/DSFA in `docs/04-datenschutzkonzept.md`.

