def _submit(client, auth, contract_id, who="requester"):
    return client.post(f"/api/contracts/{contract_id}/submit", headers=auth(who))


def _steps(client, auth, contract_id):
    return client.get(f"/api/contracts/{contract_id}", headers=auth("admin")).json()["approval_steps"]


def _decide(client, auth, step_id, who, decision="approve", comments=None):
    return client.post(f"/api/approvals/{step_id}/decision",
                       json={"decision": decision, "comments": comments}, headers=auth(who))


def test_cannot_submit_without_a_document(client, auth, make_contract):
    c = make_contract()
    r = _submit(client, auth, c["id"])
    assert r.status_code == 409
    assert "document" in r.json()["detail"].lower()


def test_only_owner_or_admin_can_submit(client, auth, make_contract, upload):
    c = make_contract()
    upload(c["id"])
    assert _submit(client, auth, c["id"], who="legal").status_code == 403


def test_low_value_submission_creates_single_legal_step(client, auth, make_contract, upload):
    c = make_contract(value="10000")
    upload(c["id"])
    r = _submit(client, auth, c["id"])
    assert r.status_code == 200
    assert r.json()["status"] == "pending_approval"
    steps = _steps(client, auth, c["id"])
    assert [(s["role"], s["status"]) for s in steps] == [("legal", "pending")]


def test_high_value_submission_creates_ordered_chain(client, auth, make_contract, upload):
    c = make_contract(value="300000")
    upload(c["id"])
    _submit(client, auth, c["id"])
    assert [s["role"] for s in _steps(client, auth, c["id"])] == ["legal", "finance", "executive"]


def test_steps_must_be_decided_in_order_by_the_right_role(client, auth, make_contract, upload):
    c = make_contract(value="60000")
    upload(c["id"])
    _submit(client, auth, c["id"])
    legal_step, finance_step = _steps(client, auth, c["id"])

    assert _decide(client, auth, legal_step["id"], "finance").status_code == 403      # wrong role
    assert _decide(client, auth, finance_step["id"], "finance").status_code == 409    # not its turn yet
    assert _decide(client, auth, legal_step["id"], "legal").status_code == 200
    assert _decide(client, auth, finance_step["id"], "finance").status_code == 200


def test_full_chain_approval_moves_contract_to_approved(client, auth, make_contract, upload):
    c = make_contract(value="300000")
    upload(c["id"])
    _submit(client, auth, c["id"])
    for step in _steps(client, auth, c["id"]):
        r = _decide(client, auth, step["id"], step["role"], comments="ok")
        assert r.status_code == 200, r.text

    contract = client.get(f"/api/contracts/{c['id']}", headers=auth("requester")).json()
    assert contract["status"] == "approved"
    assert all(s["status"] == "approved" and s["approver"] is not None for s in contract["approval_steps"])


def test_rejection_returns_to_draft_and_cancels_remaining_steps(client, auth, make_contract, upload):
    c = make_contract(value="300000")
    upload(c["id"])
    _submit(client, auth, c["id"])
    legal_step = _steps(client, auth, c["id"])[0]

    r = _decide(client, auth, legal_step["id"], "legal", decision="reject", comments="Liability cap missing")
    assert r.status_code == 200

    contract = client.get(f"/api/contracts/{c['id']}", headers=auth("requester")).json()
    assert contract["status"] == "draft"
    assert [s["status"] for s in contract["approval_steps"]] == ["rejected", "cancelled", "cancelled"]
    assert contract["approval_steps"][0]["comments"] == "Liability cap missing"


def test_resubmission_starts_a_new_round(client, auth, make_contract, upload):
    c = make_contract()
    upload(c["id"])
    _submit(client, auth, c["id"])
    _decide(client, auth, _steps(client, auth, c["id"])[0]["id"], "legal", decision="reject")
    upload(c["id"], content=b"fixed")
    assert _submit(client, auth, c["id"]).status_code == 200

    steps = _steps(client, auth, c["id"])
    assert [(s["round"], s["status"]) for s in steps] == [(1, "rejected"), (2, "pending")]


def test_step_cannot_be_decided_twice(client, auth, make_contract, upload):
    c = make_contract()
    upload(c["id"])
    _submit(client, auth, c["id"])
    step = _steps(client, auth, c["id"])[0]
    assert _decide(client, auth, step["id"], "legal").status_code == 200
    assert _decide(client, auth, step["id"], "legal").status_code == 409


def test_pending_queue_shows_only_actionable_steps_for_my_role(client, auth, make_contract, upload):
    c = make_contract(value="60000")
    upload(c["id"])
    _submit(client, auth, c["id"])

    assert len(client.get("/api/approvals/pending", headers=auth("legal")).json()) == 1
    assert client.get("/api/approvals/pending", headers=auth("finance")).json() == []

    _decide(client, auth, _steps(client, auth, c["id"])[0]["id"], "legal")
    assert client.get("/api/approvals/pending", headers=auth("legal")).json() == []
    queue = client.get("/api/approvals/pending", headers=auth("finance")).json()
    assert len(queue) == 1 and queue[0]["contract"]["id"] == c["id"]


def test_invalid_decision_value_rejected(client, auth, make_contract, upload):
    c = make_contract()
    upload(c["id"])
    _submit(client, auth, c["id"])
    assert _decide(client, auth, _steps(client, auth, c["id"])[0]["id"], "legal", decision="maybe").status_code == 422
