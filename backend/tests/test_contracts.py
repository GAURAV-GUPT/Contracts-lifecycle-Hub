def _second_requester(client, auth):
    client.post("/api/users", json={"email": "req2@example.com", "full_name": "Req Two",
                                    "role": "requester", "password": "password"}, headers=auth("admin"))
    return auth("req2@example.com")


class TestCreateAndRead:
    def test_create_contract_starts_in_draft_owned_by_creator(self, client, auth, make_contract, users):
        c = make_contract(title="Acme NDA", contract_type="nda")
        assert c["status"] == "draft"
        assert c["owner"]["email"] == "requester@example.com"
        assert c["approval_steps"] == [] and c["versions"] == []
        assert c["currency"] == "GBP"

    def test_end_date_before_start_date_is_invalid(self, client, auth):
        r = client.post("/api/contracts", json={"title": "Bad", "contract_type": "nda",
                                                "start_date": "2026-06-01", "end_date": "2026-01-01"},
                        headers=auth("requester"))
        assert r.status_code == 422

    def test_unknown_contract_returns_404(self, client, auth):
        assert client.get("/api/contracts/999", headers=auth("admin")).status_code == 404

    def test_requester_only_sees_own_contracts(self, client, auth, make_contract):
        make_contract(title="Mine")
        other = _second_requester(client, auth)
        theirs = client.post("/api/contracts", json={"title": "Theirs", "contract_type": "nda"}, headers=other).json()

        titles = [c["title"] for c in client.get("/api/contracts", headers=auth("requester")).json()]
        assert titles == ["Mine"]
        assert client.get(f"/api/contracts/{theirs['id']}", headers=auth("requester")).status_code == 404

    def test_legal_sees_all_contracts(self, client, auth, make_contract):
        make_contract(title="A")
        make_contract(title="B", who="finance")
        assert len(client.get("/api/contracts", headers=auth("legal")).json()) == 2

    def test_filter_by_type_status_and_search(self, client, auth, make_contract):
        make_contract(title="Acme NDA", contract_type="nda")
        make_contract(title="Globex MSA", contract_type="msa")
        h = auth("legal")
        assert [c["title"] for c in client.get("/api/contracts?contract_type=nda", headers=h).json()] == ["Acme NDA"]
        assert [c["title"] for c in client.get("/api/contracts?q=globex", headers=h).json()] == ["Globex MSA"]
        assert client.get("/api/contracts?status=active", headers=h).json() == []


class TestUpdate:
    def test_owner_can_edit_draft(self, client, auth, make_contract):
        c = make_contract()
        r = client.patch(f"/api/contracts/{c['id']}", json={"title": "Renamed", "value": "20000"},
                         headers=auth("requester"))
        assert r.status_code == 200
        assert r.json()["title"] == "Renamed" and r.json()["value"] == "20000.00"

    def test_cannot_edit_after_submission(self, client, auth, make_contract, upload):
        c = make_contract()
        upload(c["id"])
        client.post(f"/api/contracts/{c['id']}/submit", headers=auth("requester"))
        r = client.patch(f"/api/contracts/{c['id']}", json={"title": "Sneaky"}, headers=auth("requester"))
        assert r.status_code == 409


class TestVersions:
    def test_upload_increments_version_and_download_returns_file(self, client, auth, make_contract, upload):
        c = make_contract()
        r1 = upload(c["id"], content=b"v1 bytes")
        r2 = upload(c["id"], content=b"v2 bytes", filename="contract_v2.pdf")
        assert r1.status_code == 201 and r2.status_code == 201
        assert [r1.json()["version_no"], r2.json()["version_no"]] == [1, 2]

        versions = client.get(f"/api/contracts/{c['id']}/versions", headers=auth("requester")).json()
        assert [v["filename"] for v in versions] == ["contract.pdf", "contract_v2.pdf"]

        dl = client.get(f"/api/contracts/{c['id']}/versions/{r2.json()['id']}/download", headers=auth("legal"))
        assert dl.status_code == 200 and dl.content == b"v2 bytes"

    def test_disallowed_file_type_rejected(self, client, auth, make_contract):
        c = make_contract()
        r = client.post(f"/api/contracts/{c['id']}/versions",
                        files={"file": ("evil.exe", b"MZ", "application/octet-stream")}, headers=auth("requester"))
        assert r.status_code == 415

    def test_other_requester_cannot_upload(self, client, auth, make_contract, upload):
        c = make_contract()
        other = _second_requester(client, auth)
        r = client.post(f"/api/contracts/{c['id']}/versions",
                        files={"file": ("x.pdf", b"x", "application/pdf")}, headers=other)
        assert r.status_code == 404


class TestCounterparties:
    def test_create_and_link_counterparty(self, client, auth, make_contract):
        cp = client.post("/api/counterparties", json={"name": "Acme Ltd", "registration_no": "01234567"},
                         headers=auth("legal"))
        assert cp.status_code == 201
        c = make_contract(counterparty_id=cp.json()["id"])
        assert c["counterparty"]["name"] == "Acme Ltd"
        assert [x["name"] for x in client.get("/api/counterparties", headers=auth("requester")).json()] == ["Acme Ltd"]

    def test_unknown_counterparty_rejected(self, client, auth):
        r = client.post("/api/contracts", json={"title": "X", "contract_type": "nda", "counterparty_id": 42},
                        headers=auth("requester"))
        assert r.status_code == 422
