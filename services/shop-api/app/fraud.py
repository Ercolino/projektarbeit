"""Heuristische Erkennung manipulierter Bewertungen (Fake-/Bot-Reviews).

Die Signale sind erklärbar (wichtig für Moderation und Art. 22 DSGVO: keine
vollautomatisierte Entscheidung mit Rechtswirkung -> verdächtige Reviews gehen
in die manuelle Moderation statt automatisch gelöscht zu werden).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


@dataclass
class FraudResult:
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)

    def add(self, weight: float, reason: str) -> None:
        self.score = min(1.0, round(self.score + weight, 3))
        self.reasons.append(reason)


def _shingles(text: str, k: int = 3) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", text.lower())
    if len(words) < k:
        return {tuple(words)} if words else set()
    return {tuple(words[i : i + k]) for i in range(len(words) - k + 1)}


def jaccard(a: str, b: str) -> float:
    sa, sb = _shingles(a), _shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def assess(
    *,
    text: str,
    rating: int,
    sentiment_label: str | None,
    reviews_by_author_last_24h: int,
    recent_texts_same_product: list[str],
    order_created_at: datetime | None,
    max_reviews_per_day: int,
    now: datetime | None = None,
) -> FraudResult:
    now = now or datetime.now(timezone.utc)
    result = FraudResult()

    # 1) Burst-Verhalten eines Accounts
    if reviews_by_author_last_24h >= max_reviews_per_day:
        result.add(0.4, f"burst:{reviews_by_author_last_24h}_reviews_24h")

    # 2) (Nahezu) identische Texte -> Copy&Paste-Kampagnen
    max_sim = max((jaccard(text, other) for other in recent_texts_same_product), default=0.0)
    if max_sim >= 0.7:
        result.add(0.5, f"near_duplicate:{max_sim:.2f}")

    # 3) Widerspruch Sterne <-> Sentiment
    if sentiment_label == "negative" and rating >= 4:
        result.add(0.25, "rating_sentiment_mismatch")
    elif sentiment_label == "positive" and rating <= 2:
        result.add(0.25, "rating_sentiment_mismatch")

    # 4) Bewertung unmittelbar nach Kauf (Bot-Muster)
    if order_created_at is not None:
        if order_created_at.tzinfo is None:
            order_created_at = order_created_at.replace(tzinfo=timezone.utc)
        if now - order_created_at < timedelta(minutes=2):
            result.add(0.2, "review_immediately_after_order")

    # 5) Stilistische Auffälligkeiten
    letters = [c for c in text if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.6:
        result.add(0.1, "excessive_caps")
    if re.search(r"(.)\1{5,}", text) or re.search(r"[!?]{4,}", text):
        result.add(0.1, "repeated_characters")
    if len(text.split()) < 5 and rating in (1, 5):
        result.add(0.1, "short_extreme_review")

    return result

