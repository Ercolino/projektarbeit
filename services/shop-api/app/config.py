"""Zentrale Konfiguration.

Security-Prinzipien:
- Keine Default-Secrets: fehlende Pflichtwerte => Start bricht ab (fail closed).
- Secrets können per Datei geladen werden (``<NAME>_FILE``), kompatibel mit
  Docker-/Kubernetes-Secrets und Cloud-Key-Vault-CSI-Treibern.
"""
from __future__ import annotations

import os
from functools import lru_cache

from pydantic import BaseModel, Field


class ConfigError(RuntimeError):
    pass


def _read(name: str, default: str | None = None, *, required: bool = True) -> str:
    file_path = os.getenv(f"{name}_FILE")
    if file_path:
        with open(file_path, encoding="utf-8") as fh:
            return fh.read().strip()
    value = os.getenv(name, default)
    if required and not value:
        raise ConfigError(f"Pflicht-Konfiguration fehlt: {name}")
    return value or ""


class Settings(BaseModel):
    env: str = "production"
    database_url: str
    oidc_issuer: str
    oidc_audience: str
    oidc_jwks_url: str
    oidc_algorithms: list[str] = Field(default_factory=lambda: ["RS256"])
    pseudonym_key: str
    sentiment_url: str
    sentiment_token: str
    cors_origins: list[str] = Field(default_factory=list)
    fraud_threshold: float = 0.5
    max_reviews_per_day: int = 5

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    pseudonym_key = _read("PSEUDONYM_KEY")
    if len(pseudonym_key) < 32:
        raise ConfigError("PSEUDONYM_KEY muss mindestens 32 Zeichen lang sein")
    sentiment_token = _read("SENTIMENT_TOKEN")
    if len(sentiment_token) < 32:
        raise ConfigError("SENTIMENT_TOKEN muss mindestens 32 Zeichen lang sein")

    algorithms = [a.strip() for a in _read("OIDC_ALGORITHMS", "RS256").split(",") if a.strip()]
    # Nur asymmetrische Verfahren zulassen -> verhindert Algorithm-Confusion (HS256 mit Public Key).
    if any(not a.startswith(("RS", "PS", "ES")) for a in algorithms):
        raise ConfigError("Nur asymmetrische JWT-Algorithmen (RS*/PS*/ES*) erlaubt")

    return Settings(
        env=_read("APP_ENV", "production"),
        database_url=_read("DATABASE_URL"),
        oidc_issuer=_read("OIDC_ISSUER"),
        oidc_audience=_read("OIDC_AUDIENCE", "shop-api"),
        oidc_jwks_url=_read("OIDC_JWKS_URL"),
        oidc_algorithms=algorithms,
        pseudonym_key=pseudonym_key,
        sentiment_url=_read("SENTIMENT_URL"),
        sentiment_token=sentiment_token,
        cors_origins=[o.strip() for o in _read("CORS_ORIGINS", "", required=False).split(",") if o.strip()],
        fraud_threshold=float(_read("FRAUD_THRESHOLD", "0.5")),
        max_reviews_per_day=int(_read("MAX_REVIEWS_PER_DAY", "5")),
    )

