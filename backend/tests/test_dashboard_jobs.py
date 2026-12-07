from datetime import date, timedelta

from app.state_machine import add_months

TODAY = date.today()


def test_expiring_lists_active_contracts_within_window(client, auth, make_contract, activate):
    soon = make_contract(title="Soon")
    later = make_contract(title="Later")
    draft = make_contract(title="Draft ends soon")
    activate(soon["id"], end_date=TODAY + timedelta(days=30))
    activate(later["id"], end_date=TODAY + timedelta(days=200))
    client.patch(f"/api/contracts/{draft['id']}", json={"end_date": str(TODAY + timedelta(days=5))},
                 headers=auth("requester"))

    titles = [c["title"] for c in client.get("/api/dashboard/expiring?days=90", headers=auth("legal")).json()]
    assert titles == ["Soon"]
    assert client.get("/api/dashboard/expiring?days=10", headers=auth("legal")).json() == []


def test_expiring_respects_visibility(client, auth, make_contract, activate):
    c = make_contract(who="finance", title="Finance owned")
    activate(c["id"], end_date=TODAY + timedelta(days=10))
    assert client.get("/api/dashboard/expiring", headers=auth("requester")).json() == []


def test_summary_counts_by_status(client, auth, make_contract, activate):
    make_contract()
    make_contract()
    a = make_contract()
    activate(a["id"], end_date=TODAY + timedelta(days=365))
    summary = client.get("/api/dashboard/summary", headers=auth("legal")).json()
    assert summary["by_status"]["draft"] == 2
    assert summary["by_status"]["active"] == 1
    assert summary["total"] == 3


def test_daily_job_requires_token(client):
    assert client.post("/api/jobs/daily").status_code == 401
    assert client.post("/api/jobs/daily", headers={"X-Job-Token": "wrong"}).status_code == 401


def test_daily_job_expires_renews_and_reminds(client, auth, make_contract, activate):
    lapsed = make_contract(title="Lapsed")
    rolling = make_contract(title="Rolling")
    notice = make_contract(title="In notice window")
    activate(lapsed["id"], end_date=TODAY - timedelta(days=1), auto_renew=False)
    activate(rolling["id"], end_date=TODAY - timedelta(days=1), auto_renew=True, renewal_term_months=12)
    activate(notice["id"], end_date=TODAY + timedelta(days=20), auto_renew=False, notice_period_days=30)

    r = client.post("/api/jobs/daily", headers={"X-Job-Token": "job-token-test"})
    assert r.status_code == 200
    body = r.json()
    assert body["expired"] == [lapsed["id"]]
    assert body["renewed"] == [rolling["id"]]
    assert body["reminders"] == [notice["id"]]

    h = auth("legal")
    assert client.get(f"/api/contracts/{lapsed['id']}", headers=h).json()["status"] == "expired"
    renewed = client.get(f"/api/contracts/{rolling['id']}", headers=h).json()
    assert renewed["status"] == "active"
    assert renewed["end_date"] == str(add_months(TODAY - timedelta(days=1), 12))
