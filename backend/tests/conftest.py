"""Shared test fixtures.

Tests run against an in-memory SQLite database and a temp-dir file store, so the
suite needs no Postgres or GCP. Production uses PostgreSQL (Cloud SQL) and GCS.
"""
import os
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Base
from app.main import create_app
from app.models import Contract, ContractStatus, Role, User
from app.security import hash_password

PASSWORD = "password"


@pytest.fixture
def settings(tmp_path):
    return Settings(
        # Set CLM_TEST_DATABASE_URL to run the suite against real Postgres.
        database_url=os.environ.get("CLM_TEST_DATABASE_URL", "sqlite:///:memory:"),
        storage_backend="local",
        local_storage_path=str(tmp_path / "uploads"),
        jwt_secret="test-secret-that-is-at-least-32-bytes-long",
        esign_webhook_secret="whsec-test",
        job_token="job-token-test",
        finance_approval_threshold=50_000,
        executive_approval_threshold=250_000,
    )


@pytest.fixture
def app(settings):
    application = create_app(settings)
    yield application
    Base.metadata.drop_all(application.state.engine)
    application.state.engine.dispose()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db(app, client):
    session = app.state.SessionLocal()
    yield session
    session.close()


@pytest.fixture
def users(db):
    """One user per role: requester@example.com, legal@example.com, ..."""
    created = {}
    for role in Role:
        user = User(
            email=f"{role.value}@example.com",
            full_name=role.value.title(),
            role=role,
            hashed_password=hash_password(PASSWORD),
        )
        db.add(user)
        created[role.value] = user
    db.commit()
    return created


@pytest.fixture
def auth(client, users):
    cache: dict[str, dict] = {}

    def _headers(who: str) -> dict:
        email = who if "@" in who else f"{who}@example.com"
        if email not in cache:
            r = client.post("/api/auth/token", data={"username": email, "password": PASSWORD})
            assert r.status_code == 200, r.text
            cache[email] = {"Authorization": f"Bearer {r.json()['access_token']}"}
        return cache[email]

    return _headers


@pytest.fixture
def make_contract(client, auth):
    def _make(who: str = "requester", **overrides) -> dict:
        payload = {
            "title": "Supplier MSA",
            "contract_type": "msa",
            "value": "10000",
            "currency": "GBP",
            "start_date": "2026-01-01",
            "end_date": "2027-01-01",
        } | overrides
        r = client.post("/api/contracts", json=payload, headers=auth(who))
        assert r.status_code == 201, r.text
        return r.json()

    return _make


@pytest.fixture
def upload(client, auth):
    def _upload(contract_id: int, who: str = "requester", content: bytes = b"%PDF-1.4 test",
                filename: str = "contract.pdf"):
        return client.post(
            f"/api/contracts/{contract_id}/versions",
            files={"file": (filename, content, "application/pdf")},
            headers=auth(who),
        )

    return _upload


@pytest.fixture
def approved_contract(client, auth, make_contract, upload):
    """A low-value contract taken through legal approval."""
    c = make_contract()
    upload(c["id"])
    client.post(f"/api/contracts/{c['id']}/submit", headers=auth("requester"))
    step = client.get(f"/api/contracts/{c['id']}", headers=auth("requester")).json()["approval_steps"][0]
    r = client.post(f"/api/approvals/{step['id']}/decision", json={"decision": "approve"},
                    headers=auth("legal"))
    assert r.status_code == 200, r.text
    return client.get(f"/api/contracts/{c['id']}", headers=auth("requester")).json()


@pytest.fixture
def activate(db):
    """Force a contract into ACTIVE with given dates (bypasses workflow for dashboard/job tests)."""
    def _activate(contract_id: int, end_date: date, start_date: date | None = None, **fields):
        contract = db.get(Contract, contract_id)
        contract.status = ContractStatus.ACTIVE
        contract.end_date = end_date
        if start_date:
            contract.start_date = start_date
        for k, v in fields.items():
            setattr(contract, k, v)
        db.commit()
        return contract

    return _activate
