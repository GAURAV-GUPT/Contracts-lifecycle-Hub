import sys
import types

import pytest

from app.adapters import GCSStorage, LocalStorage, StubESignProvider, make_storage
from app.config import Settings


def test_local_storage_round_trip(tmp_path):
    store = LocalStorage(str(tmp_path))
    store.save("contracts/1/v1/a.pdf", b"data", "application/pdf")
    assert store.read("contracts/1/v1/a.pdf") == b"data"


def test_local_storage_blocks_path_traversal(tmp_path):
    with pytest.raises(ValueError):
        LocalStorage(str(tmp_path / "root")).save("../../etc/passwd", b"x", "text/plain")


def test_gcs_backend_requires_bucket():
    with pytest.raises(RuntimeError, match="CLM_GCS_BUCKET"):
        make_storage(Settings(storage_backend="gcs", gcs_bucket=None))


def test_gcs_storage_uses_bucket_blobs(monkeypatch):
    blobs: dict[str, tuple[bytes, str]] = {}

    class FakeBlob:
        def __init__(self, name):
            self.name = name

        def upload_from_string(self, data, content_type):
            blobs[self.name] = (data, content_type)

        def download_as_bytes(self):
            return blobs[self.name][0]

    class FakeBucket:
        def __init__(self, name):
            self.name = name

        def blob(self, name):
            return FakeBlob(name)

    class FakeClient:
        def bucket(self, name):
            return FakeBucket(name)

    storage_mod = types.SimpleNamespace(Client=FakeClient)
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.cloud", types.SimpleNamespace(storage=storage_mod))
    monkeypatch.setitem(sys.modules, "google.cloud.storage", storage_mod)

    store = make_storage(Settings(storage_backend="gcs", gcs_bucket="my-bucket"))
    assert isinstance(store, GCSStorage) and store.bucket.name == "my-bucket"
    store.save("contracts/1/v1/a.pdf", b"pdf", "application/pdf")
    assert blobs["contracts/1/v1/a.pdf"] == (b"pdf", "application/pdf")
    assert store.read("contracts/1/v1/a.pdf") == b"pdf"


def test_stub_esign_records_envelopes():
    esign = StubESignProvider()
    env = esign.send(contract_id=1, title="T", document=b"x", filename="a.pdf", signer_emails=["a@b.c"])
    assert env.startswith("stub-") and esign.sent[0]["contract_id"] == 1
