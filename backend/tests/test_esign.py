import hashlib
import hmac
import json

WEBHOOK_SECRET = "whsec-test"


def _post_webhook(client, payload: dict, secret: str = WEBHOOK_SECRET):
    body = json.dumps(payload).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/api/webhooks/esign", content=body,
                       headers={"Content-Type": "application/json", "X-ESign-Signature": sig})


def test_cannot_send_unapproved_contract_for_signature(client, auth, make_contract):
    c = make_contract()
    assert client.post(f"/api/contracts/{c['id']}/sign", headers=auth("requester")).status_code == 409


def test_send_for_signature_creates_envelope(client, auth, approved_contract):
    r = client.post(f"/api/contracts/{approved_contract['id']}/sign", headers=auth("requester"))
    assert r.status_code == 200
    assert r.json()["status"] == "out_for_signature"
    assert r.json()["esign_envelope_id"]


def test_webhook_with_bad_signature_is_rejected(client, auth, approved_contract):
    env = client.post(f"/api/contracts/{approved_contract['id']}/sign",
                      headers=auth("requester")).json()["esign_envelope_id"]
    r = _post_webhook(client, {"envelope_id": env, "event": "completed"}, secret="wrong")
    assert r.status_code == 401


def test_completed_webhook_activates_contract(client, auth, approved_contract):
    env = client.post(f"/api/contracts/{approved_contract['id']}/sign",
                      headers=auth("requester")).json()["esign_envelope_id"]
    assert _post_webhook(client, {"envelope_id": env, "event": "completed"}).status_code == 200

    c = client.get(f"/api/contracts/{approved_contract['id']}", headers=auth("requester")).json()
    assert c["status"] == "active" and c["signed_at"] is not None


def test_declined_webhook_returns_contract_to_approved(client, auth, approved_contract):
    env = client.post(f"/api/contracts/{approved_contract['id']}/sign",
                      headers=auth("requester")).json()["esign_envelope_id"]
    _post_webhook(client, {"envelope_id": env, "event": "declined"})
    c = client.get(f"/api/contracts/{approved_contract['id']}", headers=auth("requester")).json()
    assert c["status"] == "approved"


def test_webhook_for_unknown_envelope_returns_404(client, users):
    assert _post_webhook(client, {"envelope_id": "nope", "event": "completed"}).status_code == 404


def test_terminate_requires_legal_or_admin(client, auth, make_contract, activate):
    from datetime import date
    c = make_contract()
    activate(c["id"], end_date=date(2030, 1, 1))
    assert client.post(f"/api/contracts/{c['id']}/terminate", headers=auth("requester")).status_code == 403
    r = client.post(f"/api/contracts/{c['id']}/terminate", headers=auth("legal"))
    assert r.status_code == 200 and r.json()["status"] == "terminated"
