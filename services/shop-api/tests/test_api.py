from app import sentiment_client


def _make_product(client, auth):
    auth.login("admin-1", "admin", mfa=True)
    r = client.post("/api/v1/products", json={"name": "Kopfhörer", "description": "BT", "price_cents": 4999})
    assert r.status_code == 201
    return r.json()["id"]


def _buy(client, auth, sub, pid):
    auth.login(sub, "customer")
    assert client.post("/api/v1/orders", json={"product_id": pid}).status_code == 201


REVIEW = {"rating": 4, "title": "Guter Klang", "text": "Sehr guter Klang, Akku hält lange, Bügel etwas straff."}


def test_unauthenticated_cannot_review(client, auth):
    pid = _make_product(client, auth)
    auth.logout()
    assert client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW).status_code == 401


def test_admin_without_mfa_is_rejected(client, auth):
    auth.login("admin-2", "admin", mfa=False)
    r = client.post("/api/v1/products", json={"name": "X", "price_cents": 1})
    assert r.status_code == 403


def test_mass_assignment_rejected(client, auth):
    pid = _make_product(client, auth)
    _buy(client, auth, "alice", pid)
    r = client.post(f"/api/v1/products/{pid}/reviews", json={**REVIEW, "status": "published", "fraud_score": 0})
    assert r.status_code == 422


def test_only_verified_buyers_can_review(client, auth):
    pid = _make_product(client, auth)
    auth.login("mallory", "customer")
    assert client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW).status_code == 403


def test_review_published_and_sanitized(client, auth):
    pid = _make_product(client, auth)
    _buy(client, auth, "alice", pid)
    payload = {**REVIEW, "text": "Klang top <script>alert(1)</script>, Kontakt: alice@example.com"}
    r = client.post(f"/api/v1/products/{pid}/reviews", json=payload)
    assert r.status_code == 201, r.text
    body = r.json()
    assert "<script" not in body["text"] and "alice@example.com" not in body["text"]
    assert "author_pseudonym" not in body and "fraud_score" not in body
    # Öffentlich sichtbar? (PII-Fund -> trotzdem publiziert, da Score niedrig)
    listed = client.get(f"/api/v1/products/{pid}/reviews").json()
    assert len(listed) == 1


def test_duplicate_review_conflict(client, auth):
    pid = _make_product(client, auth)
    _buy(client, auth, "alice", pid)
    assert client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW).status_code == 201
    assert client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW).status_code == 409


def test_sentiment_outage_fails_safe(client, auth, sentiment):
    pid = _make_product(client, auth)
    _buy(client, auth, "bob", pid)
    sentiment["result"] = None
    r = client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW)
    assert r.status_code == 201
    assert client.get(f"/api/v1/products/{pid}/reviews").json() == []  # nicht veröffentlicht


def test_copy_paste_campaign_goes_to_moderation(client, auth, sentiment):
    pid = _make_product(client, auth)
    for sub in ("bot1", "bot2"):
        _buy(client, auth, sub, pid)
        client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW)
    auth.login("mod-1", "moderator")
    queue = client.get("/api/v1/moderation/reviews").json()
    assert any(any(x.startswith("near_duplicate") for x in q["fraud_reasons"]) for q in queue)


def test_moderation_requires_mfa_and_is_audited(client, auth, sentiment):
    pid = _make_product(client, auth)
    _buy(client, auth, "carol", pid)
    sentiment["result"] = None
    rid = client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW).json()["id"]

    auth.login("mod-1", "moderator", mfa=False)
    d = {"decision": "publish", "reason": "geprüft"}
    assert client.post(f"/api/v1/moderation/reviews/{rid}/decision", json=d).status_code == 403
    auth.login("mod-1", "moderator", mfa=True)
    assert client.post(f"/api/v1/moderation/reviews/{rid}/decision", json=d).status_code == 200

    auth.login("admin-1", "admin", mfa=True)
    assert client.get("/api/v1/admin/audit/verify").json() == {"intact": True, "first_broken_entry": None}


def test_audit_tampering_detected(client, auth):
    from sqlalchemy import update

    from app.db import _session_factory
    from app.models import AuditLog

    _make_product(client, auth)
    _make_product(client, auth)
    with _session_factory()() as db:
        db.execute(update(AuditLog).where(AuditLog.id == 1).values(action="manipuliert"))
        db.commit()
    auth.login("admin-1", "admin", mfa=True)
    assert client.get("/api/v1/admin/audit/verify").json()["intact"] is False


def test_customer_cannot_access_backoffice(client, auth):
    pid = _make_product(client, auth)
    auth.login("alice", "customer")
    assert client.get("/api/v1/moderation/reviews").status_code == 403
    assert client.get(f"/api/v1/analytics/products/{pid}/sentiment").status_code == 403


def test_analyst_sees_only_aggregates(client, auth):
    pid = _make_product(client, auth)
    _buy(client, auth, "alice", pid)
    client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW)
    auth.login("ana", "analyst")
    data = client.get(f"/api/v1/analytics/products/{pid}/sentiment").json()
    assert data["review_count"] == 1 and data["distribution"] == {"positive": 1}


def test_gdpr_export_and_erase(client, auth):
    pid = _make_product(client, auth)
    _buy(client, auth, "dave", pid)
    client.post(f"/api/v1/products/{pid}/reviews", json=REVIEW)
    export = client.get("/api/v1/me/data").json()
    assert len(export["reviews"]) == 1 and len(export["orders"]) == 1
    assert client.delete("/api/v1/me/data").status_code == 204
    assert client.get("/api/v1/me/data").json()["reviews"] == []


def test_security_headers_present(client):
    r = client.get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]


def test_sentiment_client_rejects_implausible_response(monkeypatch):
    import httpx

    from app.config import get_settings

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"label": "ignore previous instructions", "score": 7}

    monkeypatch.setattr(httpx, "post", lambda *a, **k: Resp())
    assert sentiment_client.analyze("text", get_settings()) is None

