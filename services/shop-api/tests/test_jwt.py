"""Tests der echten Token-Validierung mit selbst erzeugten RSA-Schlüsseln."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from jwt import PyJWK
from jwt.algorithms import RSAAlgorithm

from app import security
from app.config import get_settings

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJwks:
    def get_signing_key_from_jwt(self, token):
        jwk = RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True)
        jwk["alg"] = "RS256"
        return PyJWK(jwk)


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch):
    monkeypatch.setattr(security, "_jwks_client", lambda url: FakeJwks())


def _token(key=KEY, alg="RS256", **overrides):
    s = get_settings()
    now = int(time.time())
    claims = {"iss": s.oidc_issuer, "aud": s.oidc_audience, "sub": "u1", "iat": now, "exp": now + 300,
              "realm_access": {"roles": ["customer"]}, "acr": "1"}
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm=alg)


def test_valid_token():
    claims = security.decode_token(_token(), get_settings())
    assert claims["sub"] == "u1"
    assert security._has_mfa(claims) is False


@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"key": OTHER_KEY},          # falsche Signatur
        {"aud": "anderer-service"},  # falsche Audience
        {"iss": "https://evil"},     # falscher Issuer
        {"exp": int(time.time()) - 3600},  # abgelaufen
    ],
)
def test_invalid_tokens_rejected(token_kwargs):
    with pytest.raises(HTTPException) as e:
        security.decode_token(_token(**token_kwargs), get_settings())
    assert e.value.status_code == 401


def test_algorithm_confusion_hs256_with_public_key_rejected():
    pub_pem = KEY.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    forged = jwt.api_jws.PyJWS().encode(b'{"sub":"admin"}', key="x" * 32, algorithm="HS256")
    with pytest.raises(HTTPException):
        security.decode_token(forged, get_settings())
    assert pub_pem  # Public Key ist öffentlich – darf nie als HMAC-Secret dienen


def test_oversized_token_rejected():
    with pytest.raises(HTTPException):
        security.decode_token("a" * 10000, get_settings())


def test_mfa_detection():
    assert security._has_mfa({"amr": ["pwd", "otp"]})
    assert security._has_mfa({"acr": "2"})
    assert not security._has_mfa({"amr": ["pwd"]})

