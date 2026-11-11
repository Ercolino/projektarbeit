"""Test-Setup: SQLite + gemockte Authentifizierung und Sentiment-Service."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_URL": "sqlite:///./test_shop.db",
        "OIDC_ISSUER": "https://idp.test/realms/shop",
        "OIDC_AUDIENCE": "shop-api",
        "OIDC_JWKS_URL": "https://idp.test/realms/shop/protocol/openid-connect/certs",
        "PSEUDONYM_KEY": "test-pseudonym-key-0123456789abcdef0123",
        "SENTIMENT_URL": "http://sentiment.test",
        "SENTIMENT_TOKEN": "test-service-token-0123456789abcdef0123",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app import sentiment_client  # noqa: E402
from app.db import Base, get_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.privacy import pseudonymize  # noqa: E402
from app.security import Principal, get_current_principal  # noqa: E402

KEY = os.environ["PSEUDONYM_KEY"]


class AuthSwitch:
    """Erlaubt Tests, den angemeldeten Benutzer zu wechseln."""

    def __init__(self) -> None:
        self.principal: Principal | None = None

    def login(self, sub: str, *roles: str, mfa: bool = False) -> None:
        self.principal = Principal(pseudonymize(sub, KEY), frozenset(roles), mfa)

    def logout(self) -> None:
        self.principal = None


@pytest.fixture()
def auth():
    switch = AuthSwitch()

    def _override():
        from fastapi import HTTPException

        if switch.principal is None:
            raise HTTPException(401, "Nicht authentifiziert")
        return switch.principal

    app.dependency_overrides[get_current_principal] = _override
    yield switch
    app.dependency_overrides.clear()


@pytest.fixture()
def sentiment(monkeypatch):
    state = {"result": sentiment_client.SentimentResult("positive", 0.95)}
    monkeypatch.setattr(sentiment_client, "analyze", lambda text, settings: state["result"])
    return state


@pytest.fixture()
def client(auth, sentiment):
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)

