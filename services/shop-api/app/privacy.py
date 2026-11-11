"""Datenschutz-Bausteine: Pseudonymisierung, PII-Redaktion, Sanitizing."""
from __future__ import annotations

import hashlib
import hmac
import re

import nh3

# Reihenfolge wichtig: spezifische Muster zuerst.
_PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("[E-MAIL]", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("[URL]", re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)),
    ("[IBAN]", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")),
    ("[KARTE]", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("[TELEFON]", re.compile(r"(?<!\w)(?:\+|00)?\d[\d /()-]{7,}\d")),
]


def pseudonymize(subject: str, key: str) -> str:
    """Schlüsselabhängiges Pseudonym (HMAC-SHA256).

    Ohne den Schlüssel (im Key Vault) ist keine Rückführung auf die IdP-ID möglich;
    ein reiner Hash wäre per Wörterbuch angreifbar.
    """
    return hmac.new(key.encode(), subject.encode(), hashlib.sha256).hexdigest()


def sanitize_text(text: str) -> str:
    """Entfernt sämtliches HTML (Stored-XSS-Schutz) und Steuerzeichen."""
    cleaned = nh3.clean(text, tags=set(), attributes={}, strip_comments=True)
    # nh3 escaped Sonderzeichen; für Klartextspeicherung zurückwandeln.
    # Die Ausgabe-Kodierung übernimmt das Frontend (Defense in Depth + CSP).
    cleaned = cleaned.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    return cleaned.strip()


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Ersetzt personenbezogene Daten in Freitext durch Platzhalter.

    Gibt den bereinigten Text und die Liste gefundener Kategorien zurück.
    """
    found: list[str] = []
    for placeholder, pattern in _PII_PATTERNS:
        text, n = pattern.subn(placeholder, text)
        if n:
            found.append(placeholder.strip("[]").lower())
    return text, found

