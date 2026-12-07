def test_obligation_lifecycle(client, auth, make_contract, users):
    c = make_contract()
    r = client.post(f"/api/contracts/{c['id']}/obligations",
                    json={"description": "Quarterly SLA report", "due_date": "2026-03-31",
                          "responsible_id": users["requester"].id},
                    headers=auth("requester"))
    assert r.status_code == 201
    ob = r.json()
    assert ob["status"] == "open"

    r = client.patch(f"/api/obligations/{ob['id']}", json={"status": "completed"}, headers=auth("requester"))
    assert r.status_code == 200 and r.json()["status"] == "completed"

    listed = client.get(f"/api/contracts/{c['id']}/obligations", headers=auth("legal")).json()
    assert [o["description"] for o in listed] == ["Quarterly SLA report"]


def test_audit_trail_records_lifecycle(client, auth, approved_contract):
    cid = approved_contract["id"]
    client.post(f"/api/contracts/{cid}/sign", headers=auth("requester"))
    trail = client.get(f"/api/contracts/{cid}/audit", headers=auth("legal")).json()
    actions = [e["action"] for e in trail]
    assert actions == ["created", "version_uploaded", "submitted", "step_approved",
                       "approved", "sent_for_signature"]
    assert trail[0]["user"]["email"] == "requester@example.com"
    assert trail[3]["user"]["email"] == "legal@example.com"


def test_audit_trail_hidden_from_other_requesters(client, auth, make_contract):
    c = make_contract()
    client.post("/api/users", json={"email": "req2@example.com", "full_name": "R2", "role": "requester",
                                    "password": "password"}, headers=auth("admin"))
    assert client.get(f"/api/contracts/{c['id']}/audit", headers=auth("req2@example.com")).status_code == 404
