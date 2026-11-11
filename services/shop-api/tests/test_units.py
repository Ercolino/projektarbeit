from datetime import datetime, timedelta, timezone

from app.fraud import assess, jaccard
from app.privacy import pseudonymize, redact_pii, sanitize_text


def test_pseudonym_is_keyed_and_stable():
    a = pseudonymize("user-1", "k" * 32)
    assert a == pseudonymize("user-1", "k" * 32)
    assert a != pseudonymize("user-1", "x" * 32)
    assert "user-1" not in a


def test_sanitize_removes_html_and_scripts():
    out = sanitize_text('Super <script>alert(1)</script><b>Produkt</b> <img src=x onerror=alert(1)>')
    assert "<script" not in out and "onerror" not in out and "<b>" not in out
    assert "Produkt" in out


def test_redact_pii():
    text, found = redact_pii("Schreib mir: max@example.com oder +49 170 1234567, IBAN DE89 3704 0044 0532 0130 00")
    assert "max@example.com" not in text
    assert "1234567" not in text
    assert "DE89" not in text
    assert {"e-mail", "telefon", "iban"} <= set(found)


def test_jaccard_detects_copy_paste():
    a = "Das Produkt ist wirklich super und ich kann es nur empfehlen"
    assert jaccard(a, a) == 1.0
    assert jaccard(a, "Völlig anderer Text über Lieferung und Verpackung heute") < 0.2


def test_assess_flags_suspicious_patterns():
    now = datetime.now(timezone.utc)
    r = assess(
        text="BESTES PRODUKT EVER!!!!!",
        rating=5,
        sentiment_label="negative",
        reviews_by_author_last_24h=10,
        recent_texts_same_product=["BESTES PRODUKT EVER!!!!!"],
        order_created_at=now - timedelta(seconds=30),
        max_reviews_per_day=5,
        now=now,
    )
    assert r.score >= 0.5
    assert any(x.startswith("burst") for x in r.reasons)
    assert any(x.startswith("near_duplicate") for x in r.reasons)
    assert "rating_sentiment_mismatch" in r.reasons


def test_assess_normal_review_is_clean():
    r = assess(
        text="Die Lieferung kam pünktlich, Qualität ist gut, nur die Anleitung war etwas knapp.",
        rating=4,
        sentiment_label="positive",
        reviews_by_author_last_24h=0,
        recent_texts_same_product=[],
        order_created_at=datetime.now(timezone.utc) - timedelta(days=3),
        max_reviews_per_day=5,
    )
    assert r.score < 0.5

