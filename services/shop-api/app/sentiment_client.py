"""Client für den internen Sentiment-Service.

- Service-zu-Service-Authentifizierung per Shared Token (in Produktion: mTLS/Workload Identity).
- Es werden NUR pseudonymisierte, PII-bereinigte Texte übertragen (Datenminimierung).
- Fail-safe: Fehler/Timeouts führen nicht zur Veröffentlichung, sondern zur Moderation.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from .config import Settings

log = logging.getLogger(__name__)
ALLOWED_LABELS = {"positive", "neutral", "negative"}


@dataclass(frozen=True)
class SentimentResult:
    label: str
    score: float


def analyze(text: str, settings: Settings) -> SentimentResult | None:
    try:
        resp = httpx.post(
            f"{settings.sentiment_url.rstrip('/')}/v1/sentiment",
            json={"text": text[:4000]},
            headers={"X-Service-Token": settings.sentiment_token},
            timeout=httpx.Timeout(5.0),
            follow_redirects=False,
        )
        resp.raise_for_status()
        data = resp.json()
        label, score = str(data["label"]), float(data["score"])
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        log.warning("Sentiment-Service nicht verfügbar oder ungültige Antwort")
        return None
    # Antwort des Dienstes nicht blind vertrauen (auch bei LLM-Backend!)
    if label not in ALLOWED_LABELS or not 0.0 <= score <= 1.0:
        log.warning("Sentiment-Service lieferte unplausible Werte")
        return None
    return SentimentResult(label, score)

