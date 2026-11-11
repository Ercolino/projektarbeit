"""Interner Sentiment-Service.

Nicht aus dem Internet erreichbar (internes Netz). Zusätzlich Service-Token
(Defense in Depth); in Kubernetes ergänzend mTLS via Service Mesh.
Es werden keine Texte geloggt (Datenminimierung).
"""
from __future__ import annotations

import hmac
import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from .backends import Backend, load_backend

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sentiment-service")


def _service_token() -> str:
    path = os.getenv("SENTIMENT_TOKEN_FILE")
    token = open(path, encoding="utf-8").read().strip() if path else os.getenv("SENTIMENT_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("SENTIMENT_TOKEN fehlt oder ist zu kurz (>= 32 Zeichen)")
    return token


STATE: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    STATE["token"] = _service_token()
    STATE["backend"] = load_backend()
    log.info("Backend geladen: %s", STATE["backend"].name)
    yield


app = FastAPI(title="Sentiment-Service", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def verify_token(x_service_token: str = Header(default="")) -> None:
    # Konstante Laufzeit -> kein Timing-Angriff auf das Token.
    if not hmac.compare_digest(x_service_token.encode(), STATE["token"].encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Nicht autorisiert")


class SentimentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=5000)


class SentimentOut(BaseModel):
    label: str
    score: float
    backend: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/sentiment", response_model=SentimentOut, dependencies=[Depends(verify_token)])
def sentiment(body: SentimentIn):
    backend: Backend = STATE["backend"]
    result = backend.predict(body.text)
    return SentimentOut(label=result.label, score=round(result.score, 4), backend=backend.name)

